#!/usr/bin/env python3
"""Build Photon v1.4 × Whitecap water face-TBN isolation test v9."""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

VOXY_DRAWS_EXPECTED = '"translucentDrawBuffers": [\n        13,\n        16\n    ]'
VOXY_READ_EXPECTED = "uniform sampler2D colortex16; // distant water gbuffer 0"

BASE_REQUIRED_MARKERS = {
    "shaders/program/gbuffers_all_solid.fsh": (
        "#ifdef VOXY",
        "whitecap_ground_color = vec4(base_color.rgb, 0.0);",
        "RENDERTARGETS: 16,1",
        "whitecap_ground_color = vec4(base_color.rgb, 1.0);",
        "RENDERTARGETS: 15,1",
        "#else",
    ),
    "shaders/program/d4_deferred_shading.fsh": (
        "#if defined VOXY",
        "texelFetch(colortex16, texel, 0)",
        "vxDepthTexTrans",
        "max_of(whitecap_ground.rgb) > eps",
        "#elif !defined LOD_MOD_ACTIVE",
        "texelFetch(colortex15, texel, 0)",
    ),
    "shaders/include/buffers.glsl": (
        "const int colortex16Format = RGBA16;",
        "const int colortex2Format  = RGBA16;",
        "colortex15Format = RGBA16F",
    ),
    "shaders/program/voxy.json": (
        VOXY_DRAWS_EXPECTED,
    ),
    "shaders/program/c1_blend_layers.fsh": (
        VOXY_READ_EXPECTED,
        "texelFetch(colortex16, texel, 0)",
    ),
    "shaders/program/gbuffers_all_translucent.fsh": (
        "mat3 photon_smooth_tbn = tbn;",
        "photon_water_normal",
    ),
    "shaders/program/gbuffers_all_translucent.vsh": (
        "photon_water_normal = tbn[2];",
        "photon_water_tangent = tbn[0];",
    ),
    "shaders/settings.glsl": (
        "#define WATER_DISPLACEMENT",
        "#define WATER_WAVES",
    ),
}

V6_REQUIRED_FILES = tuple(BASE_REQUIRED_MARKERS)
WATER_FRAGMENT = "shaders/program/gbuffers_all_translucent.fsh"

FACE_TBN_ANCHOR = "    mat3 photon_smooth_tbn = tbn;\n"
FACE_TBN_INSERT = """    mat3 photon_smooth_tbn = tbn;
    // Whitecap tilts irs_Normal before Photon builds tbn in the vertex shader.
    // Because tbn is flat-qualified, it then carries one provoking vertex's wave normal
    // into the whole triangle. Rebuild a stable block-face frame for projection/classification.
    mat3 photon_face_tbn = tbn;
#ifdef PROGRAM_GBUFFERS_WATER
    if (abs(tbn[2].y) > 1e-4) {
        vec3 face_normal = vec3(0.0, sign(tbn[2].y), 0.0);
        vec2 face_tangent_xz = tbn[0].xz;
        if (dot(face_tangent_xz, face_tangent_xz) < 1e-4) {
            face_tangent_xz = vec2(tbn[1].z, -tbn[1].x);
        }
        vec3 face_tangent = abs(face_tangent_xz.x) >= abs(face_tangent_xz.y)
            ? vec3(sign(face_tangent_xz.x), 0.0, 0.0)
            : vec3(0.0, 0.0, sign(face_tangent_xz.y));
        if (dot(face_tangent, face_tangent) < 0.5) {
            face_tangent = vec3(1.0, 0.0, 0.0);
        }
        float face_handedness = sign(dot(cross(face_tangent, face_normal), tbn[1]));
        if (abs(face_handedness) < 0.5) face_handedness = 1.0;
        vec3 face_bitangent = normalize(cross(face_tangent, face_normal)) * face_handedness;
        photon_face_tbn = mat3(face_tangent, face_bitangent, face_normal);
    }
#endif
"""

REPLACEMENTS = (
    ("            vec3 flat_normal = tbn[2];", "            vec3 flat_normal = photon_face_tbn[2];"),
    ("            mat3 tbn_fixed = tbn;", "            mat3 tbn_fixed = photon_face_tbn;"),
    ("#define tbn_fixed tbn", "#define tbn_fixed photon_face_tbn"),
    ("            if (normal.y > 0.99) {", "            if (flat_normal.y > 0.99) {"),
)


def validate_v6_compatibility_sources(sources: dict[str, str]) -> None:
    for path, markers in BASE_REQUIRED_MARKERS.items():
        if path not in sources:
            raise ValueError(f"Voxy/Whitecap compatibility archive is missing {path}.")
        for marker in markers:
            if marker not in sources[path]:
                raise ValueError(
                    f"{path} is not the expected Whitecap/Voxy base; missing marker: {marker}"
                )

    solid = sources["shaders/program/gbuffers_all_solid.fsh"]
    voxy_solid = solid.split("#else", 1)[0]
    deferred = sources["shaders/program/d4_deferred_shading.fsh"]

    # Voxy keeps its original translucent G-buffer on colortex16. The solid pass
    # stores the Whitecap terrain colour there with alpha=0; Voxy water pixels are
    # distinguished later by the Voxy translucent depth texture.
    if "RENDERTARGETS: 16,1" not in voxy_solid:
        raise ValueError("The Voxy solid pass must expose the Whitecap albedo output on colortex16.")
    if "whitecap_ground_color = vec4(base_color.rgb, 0.0);" not in voxy_solid:
        raise ValueError("The Voxy Whitecap terrain marker must retain alpha=0.")
    if "texelFetch(colortex16, texel, 0)" not in deferred:
        raise ValueError("Voxy deferred shading must read the Whitecap terrain colour from colortex16.")
    if "vxDepthTexTrans" not in deferred or "max_of(whitecap_ground.rgb) > eps" not in deferred:
        raise ValueError("The Voxy water-depth and albedo-marker guards are incomplete.")
    if "uniform sampler2D colortex16; // distant water gbuffer 0" not in sources["shaders/program/c1_blend_layers.fsh"]:
        raise ValueError("Voxy's original distant-water G-buffer read must remain on colortex16.")
    if "colortex2" in VOXY_READ_EXPECTED:
        raise ValueError("Voxy's distant-water G-buffer must not be remapped to colortex2.")


def patch_shader(source: str) -> str:
    if source.count(FACE_TBN_ANCHOR) != 1:
        raise ValueError("Expected exactly one v6 smooth-TBN insertion point.")
    if "photon_face_tbn" in source:
        raise ValueError("Input already contains the v9 face-TBN patch.")
    patched = source.replace(FACE_TBN_ANCHOR, FACE_TBN_INSERT, 1)
    for old, new in REPLACEMENTS:
        count = patched.count(old)
        if count != 1:
            raise ValueError(f"Expected exactly one anchor {old!r}, found {count}.")
        patched = patched.replace(old, new, 1)
    return patched


def build(source_zip: Path, destination_zip: Path) -> None:
    if not source_zip.is_file():
        raise FileNotFoundError(f"Input v6 ZIP not found: {source_zip}")
    if source_zip.resolve() == destination_zip.resolve():
        raise ValueError("Input and output ZIP paths must differ.")
    with zipfile.ZipFile(source_zip, "r") as src:
        sources = {}
        for path in V6_REQUIRED_FILES:
            try:
                sources[path] = src.read(path).decode("utf-8")
            except KeyError as exc:
                raise ValueError(f"Missing compatibility file: {path}") from exc
        validate_v6_compatibility_sources(sources)
        original_shader = sources[WATER_FRAGMENT]
        patched_shader = patch_shader(original_shader)

        destination_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            destination_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as dst:
            for info in src.infolist():
                data = b"" if info.is_dir() else src.read(info.filename)
                if info.filename == WATER_FRAGMENT:
                    data = patched_shader.encode("utf-8")
                dst.writestr(info, data)

    with zipfile.ZipFile(destination_zip, "r") as result, zipfile.ZipFile(source_zip, "r") as original:
        bad = result.testzip()
        if bad:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}.")
        changed = []
        for name in original.namelist():
            if original.read(name) != result.read(name):
                changed.append(name)
        if changed != [WATER_FRAGMENT]:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError(f"Expected only {WATER_FRAGMENT} to change; got {changed}.")
        final_shader = result.read(WATER_FRAGMENT).decode("utf-8")
        if final_shader.count("photon_face_tbn") < 5:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError("The stable face-TBN path is incomplete in the output.")
        if "#define tbn_fixed photon_face_tbn" not in final_shader:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError("Water projection is not using the rebuilt face frame.")
        settings = result.read("shaders/settings.glsl").decode("utf-8")
        if "#define WATER_DISPLACEMENT" not in settings:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError("Photon's native water displacement was unexpectedly changed.")
        if "#define WATER_WAVES" not in settings:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError("Photon's fragment-level water waves were unexpectedly changed.")

    print(f"Test ZIP written: {destination_zip}")
    print(f"Changed only: {WATER_FRAGMENT}")
    print("Preserved: Whitecap shaderPackShading, Whitecap geometric waves, Photon WATER_DISPLACEMENT and WATER_WAVES.")
    print("Voxy's colortex16 remains exclusive to its water G-buffer and untouched by opaque terrain.")
    print("ZIP CRC and one-file-only checks passed. In-game rendering still needs user verification.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Voxy-buffer-isolated Photon/Whitecap base ZIP")
    parser.add_argument(
        "output_zip",
        nargs="?",
        type=Path,
        default=Path("photon_v1.4-patch.zip"),
        help="Output ZIP (default: photon_v1.4-patch.zip)",
    )
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
