#!/usr/bin/env python3
"""Build Photon v1.4 × Whitecap 2.4.2 compatibility candidate v6."""

from __future__ import annotations
import argparse, hashlib, sys, zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
SOLID = "shaders/program/gbuffers_all_solid.fsh"
DEFERRED = "shaders/program/d4_deferred_shading.fsh"
BUFFERS = "shaders/include/buffers.glsl"
VOXY_JSON = "shaders/program/voxy.json"
VOXY_BLEND = "shaders/program/c1_blend_layers.fsh"
WATER_FSH = "shaders/program/gbuffers_all_translucent.fsh"
WATER_VSH = "shaders/program/gbuffers_all_translucent.vsh"

OLD_SOLID_OUTPUTS = """layout(
    location = 0
) out vec4 gbuffer_data_0; // albedo, block ID, flat normal, light levels
layout(
    location = 1
) out vec4 gbuffer_data_1; // detailed normal, specular map (optional)

/* RENDERTARGETS: 1 */

#ifdef NORMAL_MAPPING
/* RENDERTARGETS: 1,2 */
#endif

#ifdef SPECULAR_MAPPING
/* RENDERTARGETS: 1,2 */
#endif"""
NEW_SOLID_OUTPUTS = """#ifdef VOXY
// Keep Voxy's original colortex16 water G-buffer and preserve colortex2 for Photon normal/specular data.
// Terrain albedo shares colortex16 with an alpha-zero marker; Voxy translucent pixels overwrite it.
layout(location = 0) out vec4 whitecap_ground_color;
layout(location = 1) out vec4 gbuffer_data_0;
layout(location = 2) out vec4 gbuffer_data_1;
/* RENDERTARGETS: 16,1 */
#ifdef NORMAL_MAPPING
/* RENDERTARGETS: 16,1,2 */
#endif
#ifdef SPECULAR_MAPPING
/* RENDERTARGETS: 16,1,2 */
#endif
#else
#ifdef LOD_MOD_ACTIVE
// Distant Horizons owns colortex15 as its combined depth. Do not let Whitecap treat packed data as a colour.
layout(location = 0, index = 0) out vec4 gbuffer_data_0;
layout(location = 1) out vec4 gbuffer_data_1;
/* RENDERTARGETS: 1 */
#ifdef NORMAL_MAPPING
/* RENDERTARGETS: 1,2 */
#endif
#ifdef SPECULAR_MAPPING
/* RENDERTARGETS: 1,2 */
#endif
#else
// With no LOD mod, colortex15 is otherwise unused and can safely hold the washed albedo.
layout(location = 0) out vec4 whitecap_ground_color;
layout(location = 1) out vec4 gbuffer_data_0;
layout(location = 2) out vec4 gbuffer_data_1;
/* RENDERTARGETS: 15,1 */
#ifdef NORMAL_MAPPING
/* RENDERTARGETS: 15,1,2 */
#endif
#ifdef SPECULAR_MAPPING
/* RENDERTARGETS: 15,1,2 */
#endif
#endif
#endif"""

OLD_ALBEDO_PACK = "    gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);"
NEW_ALBEDO_PACK = """#if defined VOXY
    // Alpha zero marks ordinary terrain albedo. Voxy translucent rendering keeps its packed G-buffer.
    whitecap_ground_color = vec4(base_color.rgb, 0.0);
#elif !defined LOD_MOD_ACTIVE
    // Without LOD mods, colortex15 is the spare full-resolution target.
    whitecap_ground_color = vec4(base_color.rgb, 1.0);
#endif

""" + OLD_ALBEDO_PACK

OLD_DEFERRED_ALBEDO = """        vec3 albedo = vec3(data[0], data[1].x);
        uint material_mask = uint(255.0 * data[1].y);"""
NEW_DEFERRED_ALBEDO = """        vec3 albedo = vec3(data[0], data[1].x);
#if defined VOXY
        // Voxy keeps its water G-buffer in colortex16. Read the Whitecap terrain marker only
        // where neither opaque LOD terrain nor Voxy translucent geometry covers this pixel.
        vec4 whitecap_ground = texelFetch(colortex16, texel, 0);
        float voxy_translucent_depth = texelFetch(vxDepthTexTrans, texel, 0).x;
        if (!is_lod && voxy_translucent_depth >= 1.0
            && whitecap_ground.a <= eps
            && max_of(whitecap_ground.rgb) > eps) {
            albedo = whitecap_ground.rgb;
        }
#elif !defined LOD_MOD_ACTIVE
        // Without LOD mods, colortex15 is the spare full-resolution target used for washed albedo.
        vec4 whitecap_ground = texelFetch(colortex15, texel, 0);
        if (whitecap_ground.a > 0.5) albedo = whitecap_ground.rgb;
#endif
        uint material_mask = uint(255.0 * data[1].y);"""

OLD_WATER_OUTPUTS = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 refraction_data;
layout(location = 1) out vec4 fragment_color;

/* RENDERTARGETS: 3,13 */
#else"""
NEW_WATER_OUTPUTS = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 fragment_color;
layout(location = 1) out vec4 refraction_data;

/* RENDERTARGETS: 13,3 */
#else"""

OLD_TBN_VSH = "flat out mat3 tbn;"
NEW_TBN_VSH = """flat out mat3 tbn; // Keep face frame flat for water projection and top/side classification.
#if defined PROGRAM_GBUFFERS_WATER
out vec3 photon_water_normal;
out vec3 photon_water_tangent;
#endif"""
OLD_TBN_FSH = "flat in mat3 tbn;"
NEW_TBN_FSH = """flat in mat3 tbn;
#if defined PROGRAM_GBUFFERS_WATER
in vec3 photon_water_normal;
in vec3 photon_water_tangent;
#endif"""
OLD_NORMAL_FLIP = """#if defined PROGRAM_GBUFFERS_WATER
    // Fix issue where the normal of the bottom of the water surface is flipped
    if (dot(position_scene, tbn[2]) > 0.0) {
        tbn[2] = -tbn[2];
    }
#endif"""
NEW_NORMAL_FLIP = """#if defined PROGRAM_GBUFFERS_WATER
    // Fix issue where the normal of the bottom of the water surface is flipped
    if (dot(position_scene, tbn[2]) > 0.0) {
        tbn[2] = -tbn[2];
    }
    photon_water_normal = tbn[2];
    photon_water_tangent = tbn[0];
#endif"""
OLD_NORMAL_INIT = """    Material material;
    vec3 normal = tbn[2];
    vec3 normal_tangent = vec3(0.0, 0.0, 1.0);"""
NEW_NORMAL_INIT = """    Material material;
    // Keep Photon's flat face frame for water projection/classification, but shade with the
    // smoothly interpolated Whitecap per-vertex normal and tangent.
    mat3 photon_smooth_tbn = tbn;
#ifdef PROGRAM_GBUFFERS_WATER
    vec3 smooth_normal = normalize(photon_water_normal);
    vec3 smooth_tangent = photon_water_tangent
        - smooth_normal * dot(smooth_normal, photon_water_tangent);
    float smooth_tangent_length = length(smooth_tangent);
    if (smooth_tangent_length > 1e-4) {
        smooth_tangent /= smooth_tangent_length;
    } else {
        vec3 fallback_axis = abs(smooth_normal.y) < 0.999
            ? vec3(0.0, 1.0, 0.0)
            : vec3(1.0, 0.0, 0.0);
        smooth_tangent = normalize(cross(fallback_axis, smooth_normal));
    }
    float smooth_handedness = sign(dot(cross(smooth_normal, smooth_tangent), tbn[1]));
    if (abs(smooth_handedness) < 0.5) smooth_handedness = 1.0;
    vec3 smooth_bitangent = normalize(cross(smooth_normal, smooth_tangent)) * smooth_handedness;
    photon_smooth_tbn = mat3(smooth_tangent, smooth_bitangent, smooth_normal);
#endif
    vec3 normal = photon_smooth_tbn[2];
    vec3 normal_tangent = vec3(0.0, 0.0, 1.0);"""

VOXY_DRAWS_EXPECTED = '"translucentDrawBuffers": [\n        13,\n        16\n    ]'
VOXY_READ_EXPECTED = "uniform sampler2D colortex16; // distant water gbuffer 0"

def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected exactly one anchor, found {count}.")
    return text.replace(old, new, 1)

def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input Photon ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must differ.")
    actual = sha1_file(source)
    if actual != EXPECTED_SHA1:
        raise ValueError(f"Only clean official Photon v1.4 is accepted. Expected {EXPECTED_SHA1}, got {actual}.")

    with zipfile.ZipFile(source, "r") as src:
        infos = src.infolist()
        files = {info.filename: src.read(info.filename) for info in infos if not info.is_dir()}

    required = [SOLID, DEFERRED, BUFFERS, VOXY_JSON, VOXY_BLEND, WATER_FSH, WATER_VSH]
    for path in required:
        if path not in files:
            raise ValueError(f"Required Photon file is missing: {path}")

    texts = {path: files[path].decode("utf-8") for path in required}

    solid = texts[SOLID]
    if "whitecap_ground_color" in solid or "whitecap_wash(" in solid:
        raise ValueError("Input already appears to contain a Whitecap compatibility patch.")
    solid = replace_once(solid, OLD_SOLID_OUTPUTS, NEW_SOLID_OUTPUTS, "solid MRT declarations")
    solid = replace_once(solid, OLD_ALBEDO_PACK, NEW_ALBEDO_PACK, "solid albedo output")

    deferred = texts[DEFERRED]
    deferred = replace_once(
        deferred,
        "uniform sampler2D colortex1; // gbuffer 0\n",
        "uniform sampler2D colortex1; // gbuffer 0\n"
        "#ifdef VOXY\n"
        "uniform sampler2D colortex16; // Whitecap terrain marker shares the target; Voxy water G-buffer remains in colortex16\n"
        "#elif !defined LOD_MOD_ACTIVE\n"
        "uniform sampler2D colortex15; // Whitecap albedo; spare target when no LOD mod is active\n"
        "#endif\n",
        "deferred albedo sampler",
    )
    deferred = replace_once(deferred, OLD_DEFERRED_ALBEDO, NEW_DEFERRED_ALBEDO, "deferred albedo selection")

    buffers = texts[BUFFERS]
    buffers = replace_once(
        buffers,
        "const int colortex15Format = R32F;           // full res    | LoD combined depth buffer (d1 -> c2)",
        "#ifdef LOD_MOD_ACTIVE\n"
        "const int colortex15Format = R32F;           // full res    | LoD combined depth buffer (d1 -> c2)\n"
        "#else\n"
        "const int colortex15Format = RGBA16F;        // full res    | Whitecap washed terrain albedo (solid -> d4)\n"
        "#endif",
        "colortex15 format",
    )
    buffers = replace_once(
        buffers,
        "const bool colortex15Clear = false;",
        "#ifdef LOD_MOD_ACTIVE\n"
        "const bool colortex15Clear = false;\n"
        "#else\n"
        "const bool colortex15Clear = true;\n"
        "const vec4 colortex15ClearColor = vec4(0.0, 0.0, 0.0, 0.0);\n"
        "#endif",
        "colortex15 clear",
    )

    voxy_json = texts[VOXY_JSON]
    voxy_blend = texts[VOXY_BLEND]
    if VOXY_DRAWS_EXPECTED not in voxy_json:
        raise ValueError("Photon Voxy translucent draw target must remain colortex16.")
    if VOXY_READ_EXPECTED not in voxy_blend or "texelFetch(colortex16, texel, 0)" not in voxy_blend:
        raise ValueError("Photon Voxy blend pass must keep reading its original colortex16 water G-buffer.")

    water_fsh = texts[WATER_FSH]
    water_fsh = replace_once(water_fsh, OLD_WATER_OUTPUTS, NEW_WATER_OUTPUTS, "water output mapping")
    water_vsh = texts[WATER_VSH]
    water_vsh = replace_once(water_vsh, OLD_TBN_VSH, NEW_TBN_VSH, "water vertex TBN")
    water_fsh = replace_once(water_fsh, OLD_TBN_FSH, NEW_TBN_FSH, "water fragment TBN")
    water_vsh = replace_once(water_vsh, OLD_NORMAL_FLIP, NEW_NORMAL_FLIP, "water normal export")
    water_fsh = replace_once(water_fsh, OLD_NORMAL_INIT, NEW_NORMAL_INIT, "water smooth TBN initialization")
    water_fsh = water_fsh.replace("normal = tbn * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("normal = tbn_fixed * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("tbn[2],", "photon_smooth_tbn[2],")
    water_fsh = water_fsh.replace("dot(tbn[2], direction_world)", "dot(photon_smooth_tbn[2], direction_world)")

    patched_texts = {
        SOLID: solid,
        DEFERRED: deferred,
        BUFFERS: buffers,
        VOXY_JSON: voxy_json,
        VOXY_BLEND: voxy_blend,
        WATER_FSH: water_fsh,
        WATER_VSH: water_vsh,
    }
    originals = dict(files)
    for path, text in patched_texts.items():
        files[path] = text.encode("utf-8")

    # voxy.json and c1_blend_layers.fsh are checked as compatibility anchors, not rewritten.
    expected_changed = {SOLID, DEFERRED, BUFFERS, WATER_FSH, WATER_VSH}
    changed = {path for path in files if files[path] != originals[path]}
    if changed != expected_changed:
        raise RuntimeError(f"Unexpected changed file set: {sorted(changed)}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as src, zipfile.ZipFile(
        destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as dst:
        for info in infos:
            dst.writestr(info, b"" if info.is_dir() else files[info.filename])

    with zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}.")
        s = result.read(SOLID).decode("utf-8")
        d = result.read(DEFERRED).decode("utf-8")
        b = result.read(BUFFERS).decode("utf-8")
        j = result.read(VOXY_JSON).decode("utf-8")
        c = result.read(VOXY_BLEND).decode("utf-8")
        wf = result.read(WATER_FSH).decode("utf-8")
        wv = result.read(WATER_VSH).decode("utf-8")

        checks = [
            ("location = 0) out vec4 whitecap_ground_color", s),
            ("location = 0, index = 0) out vec4 gbuffer_data_0", s),
            ("whitecap_ground_color = vec4(base_color.rgb, 0.0);", s),
            ("whitecap_ground_color = vec4(base_color.rgb, 1.0);", s),
            ("layout(location = 0) out vec4 fragment_color;", wf),
            ("layout(location = 1) out vec4 refraction_data;", wf),
            ("RENDERTARGETS: 13,3", wf),
            ("texelFetch(colortex16, texel, 0)", d),
            ("texelFetch(colortex15, texel, 0)", d),
            ("colortex15Format = RGBA16F", b),
            ("colortex15ClearColor", b),
            (VOXY_DRAWS_EXPECTED, j),
            (VOXY_READ_EXPECTED, c),
            ("texelFetch(colortex16, texel, 0)", c),
            ("const int colortex16Format = RGBA16;", b),
            ("const int colortex2Format  = RGBA16;", b),
            ("float voxy_translucent_depth = texelFetch(vxDepthTexTrans, texel, 0).x;", d),
            ("whitecap_ground.a <= eps", d),
            ("max_of(whitecap_ground.rgb) > eps", d),
            ("photon_water_normal", wf),
            ("photon_water_tangent", wf),
            ("photon_water_normal = tbn[2]", wv),
            ("photon_water_tangent = tbn[0]", wv),
        ]
        for needle, body in checks:
            if needle not in body:
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Post-write check failed: missing {needle}")
        if "whitecap_wash(" in s:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Photon host shader must not call Whitecap's injected helper directly.")
        if "colortex17" in "\n".join([s, d, b, j, c, wf, wv]):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Unexpected colortex17 reference.")

    print(f"Compatibility v6 written to: {destination}")
    print(f"Input SHA-1: {actual}")
    print("Changed exactly 5 files. No direct whitecap_wash() calls and no colortex17.")
    print("No-LOD runtime uses free colortex15; VOXY preserves the original colortex16 water G-buffer and colortex2 normal/specular buffer.")
    print("VOXY terrain albedo uses an alpha-zero marker in colortex16 and is skipped where Voxy translucent depth is present.")
    print("Static ZIP verification passed. Iris runtime compilation and in-game appearance remain to be tested.")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Clean official Photon v1.4 ZIP")
    parser.add_argument("output_zip", type=Path, help="Compatibility v6 output ZIP")
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
