#!/usr/bin/env python3
"""Build a Photon v1.4 × Whitecap 2.4.2 compatibility candidate (v6)."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
SOLID = "shaders/program/gbuffers_all_solid.fsh"
DEFERRED = "shaders/program/d4_deferred_shading.fsh"
BUFFERS = "shaders/include/buffers.glsl"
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
NEW_SOLID_OUTPUTS = """layout(location = 0) out vec4 whitecap_ground_color; // ordinary albedo target for Whitecap's beach wash
layout(location = 1) out vec4 gbuffer_data_0; // albedo, block ID, flat normal, light levels
layout(location = 2) out vec4 gbuffer_data_1; // detailed normal, specular map (optional)

/* RENDERTARGETS: 17,1 */

#ifdef NORMAL_MAPPING
/* RENDERTARGETS: 17,1,2 */
#endif

#ifdef SPECULAR_MAPPING
/* RENDERTARGETS: 17,1,2 */
#endif"""

OLD_PACK_ANCHOR = "    gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);"
NEW_PACK_ANCHOR = """    // Separate un-packed albedo target: Whitecap modifies this after hostMain().
    // Alpha marks pixels for which this solid pass wrote a valid albedo sample.
    whitecap_ground_color = vec4(base_color.rgb, 1.0);

""" + OLD_PACK_ANCHOR

OLD_DEFERRED_ALBEDO = """        vec3 albedo = vec3(data[0], data[1].x);
        uint material_mask = uint(255.0 * data[1].y);"""
NEW_DEFERRED_ALBEDO = """        vec3 albedo = vec3(data[0], data[1].x);
        // If the solid pass wrote an ordinary albedo target, it may contain Whitecap's beach wash.
        // The packed G-buffer remains untouched and continues to own material ID, normals and light data.
        vec4 whitecap_ground = texelFetch(colortex17, texel, 0);
        if (!is_lod && whitecap_ground.a > 0.5) {
            albedo = whitecap_ground.rgb;
        }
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
NEW_TBN_VSH = """flat out mat3 tbn; // Keep the face frame flat for water projection and top/side classification.
#if defined PROGRAM_GBUFFERS_WATER
out vec3 photon_water_normal; // Whitecap's per-vertex tilt, smoothly interpolated for lighting.
out vec3 photon_water_tangent; // Matching tangent for a stable smooth shading frame.
#endif"""
OLD_TBN_FSH = "flat in mat3 tbn;"
NEW_TBN_FSH = """flat in mat3 tbn;
#if defined PROGRAM_GBUFFERS_WATER
in vec3 photon_water_normal;
in vec3 photon_water_tangent;
#endif"""
OLD_WATER_NORMAL_FLIP = """#if defined PROGRAM_GBUFFERS_WATER
    // Fix issue where the normal of the bottom of the water surface is flipped
    if (dot(position_scene, tbn[2]) > 0.0) {
        tbn[2] = -tbn[2];
    }
#endif"""
NEW_WATER_NORMAL_FLIP = """#if defined PROGRAM_GBUFFERS_WATER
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

    // Whitecap tilts each water vertex. Keep Photon's flat face frame for water
    // projection/classification, but use its smoothly interpolated frame for shading.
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
    vec3 smooth_bitangent
        = normalize(cross(smooth_normal, smooth_tangent)) * smooth_handedness;
    photon_smooth_tbn = mat3(smooth_tangent, smooth_bitangent, smooth_normal);
#endif

    vec3 normal = photon_smooth_tbn[2];
    vec3 normal_tangent = vec3(0.0, 0.0, 1.0);"""

def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label} anchor; found {count}.")
    return text.replace(old, new, 1)

def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input Photon ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must differ.")
    actual = sha1_file(source)
    if actual != EXPECTED_SHA1:
        raise ValueError(f"Only clean official Photon v1.4 is accepted. Expected {EXPECTED_SHA1}; got {actual}.")

    with zipfile.ZipFile(source, "r") as src:
        files = {info.filename: src.read(info.filename) for info in src.infolist() if not info.is_dir()}
        infos = src.infolist()

    solid = files[SOLID].decode("utf-8")
    deferred = files[DEFERRED].decode("utf-8")
    buffers = files[BUFFERS].decode("utf-8")
    water_fsh = files[WATER_FSH].decode("utf-8")
    water_vsh = files[WATER_VSH].decode("utf-8")

    if "whitecap_wash(base_color)" in solid or "whitecap_ground_color" in solid:
        raise ValueError("Input already contains a Whitecap albedo adapter.")

    solid = replace_once(solid, OLD_SOLID_OUTPUTS, NEW_SOLID_OUTPUTS, "solid MRT outputs")
    solid = replace_once(solid, OLD_PACK_ANCHOR, NEW_PACK_ANCHOR, "solid albedo assignment")

    if "uniform sampler2D colortex17;" in deferred:
        raise ValueError("Deferred albedo adapter already present.")
    deferred = replace_once(
        deferred,
        "uniform sampler2D colortex1; // gbuffer 0\n",
        "uniform sampler2D colortex1; // gbuffer 0\nuniform sampler2D colortex17; // un-packed solid albedo, optionally washed by Whitecap\n",
        "deferred sampler",
    )
    deferred = replace_once(deferred, OLD_DEFERRED_ALBEDO, NEW_DEFERRED_ALBEDO, "deferred albedo decode")

    if "colortex17Format" in buffers:
        raise ValueError("colortex17 is already declared in the buffer directives.")
    old_voxy_block = """#ifdef VOXY
// Ty Cortex for the extra color textures!
const int colortex16Format = RGBA16; // Voxy water gbuffer data
const bool colortex16Clear = true;
const vec4 colortex16ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
#endif"""
    # tolerate the whitespace exactly as shipped in the Photon v1.4 source
    old_voxy_block_actual = """#ifdef VOXY 
// Ty Cortex for the extra color textures! 
const int colortex16Format = RGBA16; // Voxy water gbuffer data 
const bool colortex16Clear = true;
const vec4 colortex16ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
#endif"""
    if old_voxy_block in buffers:
        old_voxy_block_actual = old_voxy_block
    new_voxy_block = old_voxy_block_actual + """
    
// Separate, cleared albedo target so Whitecap can wash colour without touching the packed G-buffer.
const int colortex17Format = RGBA16F;
const bool colortex17Clear = true;
const vec4 colortex17ClearColor = vec4(0.0, 0.0, 0.0, 0.0);"""
    buffers = replace_once(buffers, old_voxy_block_actual, new_voxy_block, "Voxy buffer directive block")

    water_fsh = replace_once(water_fsh, OLD_WATER_OUTPUTS, NEW_WATER_OUTPUTS, "water output mapping")
    water_vsh = replace_once(water_vsh, OLD_TBN_VSH, NEW_TBN_VSH, "water vertex TBN declaration")
    water_fsh = replace_once(water_fsh, OLD_TBN_FSH, NEW_TBN_FSH, "water fragment TBN declaration")
    water_vsh = replace_once(water_vsh, OLD_WATER_NORMAL_FLIP, NEW_WATER_NORMAL_FLIP, "water normal flip/output")
    water_fsh = replace_once(water_fsh, OLD_NORMAL_INIT, NEW_NORMAL_INIT, "water normal initialization")
    water_fsh = water_fsh.replace("normal = tbn * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("normal = tbn_fixed * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("tbn[2],", "photon_smooth_tbn[2],")
    water_fsh = water_fsh.replace("dot(tbn[2], direction_world)", "dot(photon_smooth_tbn[2], direction_world)")

    files[SOLID] = solid.encode()
    files[DEFERRED] = deferred.encode()
    files[BUFFERS] = buffers.encode()
    files[WATER_FSH] = water_fsh.encode()
    files[WATER_VSH] = water_vsh.encode()

    expected = {SOLID, DEFERRED, BUFFERS, WATER_FSH, WATER_VSH}
    with zipfile.ZipFile(source, "r") as src:
        original = {info.filename: src.read(info.filename) for info in src.infolist() if not info.is_dir()}
    changed = {path for path in files if files[path] != original[path]}
    if changed != expected:
        raise RuntimeError(f"Unexpected changed files: {sorted(changed)}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as src, zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
        for info in infos:
            dst.writestr(info, b"" if info.is_dir() else files[info.filename])

    with zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}.")
        s = result.read(SOLID).decode()
        d = result.read(DEFERRED).decode()
        b = result.read(BUFFERS).decode()
        wf = result.read(WATER_FSH).decode()
        wv = result.read(WATER_VSH).decode()
        combined = "\n".join((s, d, b, wf, wv))
        required = [
            "layout(location = 0) out vec4 whitecap_ground_color;",
            "layout(location = 1) out vec4 gbuffer_data_0;",
            "layout(location = 2) out vec4 gbuffer_data_1;",
            "RENDERTARGETS: 17,1,2",
            "whitecap_ground_color = vec4(base_color.rgb, 1.0);",
            "uniform sampler2D colortex17;",
            "if (!is_lod && whitecap_ground.a > 0.5)",
            "const int colortex17Format = RGBA16F;",
            "const bool colortex17Clear = true;",
            "layout(location = 0) out vec4 fragment_color;",
            "layout(location = 1) out vec4 refraction_data;",
            "out vec3 photon_water_normal;",
            "out vec3 photon_water_tangent;",
            "in vec3 photon_water_normal;",
            "in vec3 photon_water_tangent;",
            "photon_water_normal = tbn[2];",
            "photon_water_tangent = tbn[0];",
            "photon_smooth_tbn",
        ]
        missing = [item for item in required if item not in combined]
        if missing:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Post-write verification failed: {missing}")
        if "whitecap_wash(base_color)" in s or "photon_whitecap_wash_noop" in s:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The invalid manual Whitecap function call/no-op from v5 remains.")
        if s.index("whitecap_ground_color = vec4(base_color.rgb, 1.0);") > s.index(OLD_PACK_ANCHOR):
            destination.unlink(missing_ok=True)
            raise RuntimeError("The ordinary albedo output is written after the packed G-buffer.")
    print(f"Compatibility v6 written: {destination}")
    print(f"Input SHA-1: {actual}")
    print("Changed 5 GLSL files. No direct whitecap_wash() call remains in Photon source.")
    print("Static ZIP checks passed; Iris runtime compilation and visual verification are still required.")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path)
    parser.add_argument("output_zip", type=Path)
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
