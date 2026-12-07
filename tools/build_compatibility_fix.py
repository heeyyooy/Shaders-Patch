#!/usr/bin/env python3
"""Build a Photon v1.4 archive with Whitecap-aware packed-G-buffer washing and smooth water shading."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"

SOLID = "shaders/program/gbuffers_all_solid.fsh"
WATER_FSH = "shaders/program/gbuffers_all_translucent.fsh"
WATER_VSH = "shaders/program/gbuffers_all_translucent.vsh"
TERRAIN_WRAPPERS = (
    "shaders/world0/gbuffers_terrain.fsh",
    "shaders/world1/gbuffers_terrain.fsh",
    "shaders/world-1/gbuffers_terrain.fsh",
)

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

WASH_PACK_ANCHOR = "    gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);"
WASH_CALL = """#ifdef PHOTON_WHITECAP_GROUND
    // Whitecap's wash modifies plain albedo before Photon packs its G-buffer channels.
    whitecap_wash(base_color);
#endif

"""
WASH_NOOP = """
#ifdef PHOTON_WHITECAP_GROUND
// Whitecap also appends a wash call after hostMain(). That output is packed data;
// the real wash has already been applied to base_color above, so neutralize the second call.
void photon_whitecap_wash_noop(inout vec4 c) {}
#define whitecap_wash(c) photon_whitecap_wash_noop(c)
#endif
"""

OLD_TBN_VSH = "flat out mat3 tbn;"
NEW_TBN_VSH = """flat out mat3 tbn; // Keep the face frame flat for water projection and top/side classification.
#if defined PROGRAM_GBUFFERS_WATER
out vec3 photon_water_normal; // Whitecap's per-vertex tilt, smoothly interpolated for lighting.
out vec3 photon_water_tangent; // The matching per-vertex tangent, for a stable smooth shading frame.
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
    // projection/classification, but use its smoothly interpolated normal for shading.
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
        raise ValueError(f"Expected exactly one {label} anchor, found {count}.")
    return text.replace(old, new, 1)


def patch_shader_sources(files: dict[str, bytes]) -> dict[str, bytes]:
    try:
        solid = files[SOLID].decode("utf-8")
        water_fsh = files[WATER_FSH].decode("utf-8")
        water_vsh = files[WATER_VSH].decode("utf-8")
        wrappers = {path: files[path].decode("utf-8") for path in TERRAIN_WRAPPERS}
    except KeyError as exc:
        raise ValueError(f"Required Photon shader is missing: {exc}") from exc

    if "whitecap_wash(base_color);" in solid or "photon_whitecap_wash_noop" in solid:
        raise ValueError("The compatibility patch is already present in the terrain shader.")

    # Only the Whitecap-patched terrain program opts into pre-pack washing.
    for path, wrapper in list(wrappers.items()):
        define = "#define PROGRAM_GBUFFERS_TERRAIN\n"
        wrappers[path] = replace_once(
            wrapper,
            define,
            define + "#define PHOTON_WHITECAP_GROUND\n",
            f"{path} terrain selector",
        )

    # Apply the real wash to plain albedo before Photon packs material/normal/light data.
    solid = replace_once(solid, WASH_PACK_ANCHOR, WASH_CALL + WASH_PACK_ANCHOR, "packed albedo")
    if not solid.rstrip().endswith("}"):
        raise ValueError("Unexpected end of Photon terrain shader; cannot place the wash guard safely.")
    solid = solid.rstrip() + "\n" + WASH_NOOP

    # Whitecap's water foam output must be the visible colour, never Photon refraction data.
    water_fsh = replace_once(water_fsh, OLD_WATER_OUTPUTS, NEW_WATER_OUTPUTS, "water output mapping")

    # Retain Photon’s flat face frame for water UVs; add smooth Whitecap normal/tangent varyings for shading.
    water_vsh = replace_once(water_vsh, OLD_TBN_VSH, NEW_TBN_VSH, "water vertex TBN declaration")
    water_fsh = replace_once(water_fsh, OLD_TBN_FSH, NEW_TBN_FSH, "water fragment TBN declaration")
    water_vsh = replace_once(water_vsh, OLD_WATER_NORMAL_FLIP, NEW_WATER_NORMAL_FLIP, "water normal flip/output")
    water_fsh = replace_once(water_fsh, OLD_NORMAL_INIT, NEW_NORMAL_INIT, "water normal initialization")

    # Keep flat tbn/tbn_fixed for water projection and top/side classification.
    # Use the interpolated frame only for lighting and tangent-space normal transforms.
    water_fsh = water_fsh.replace("normal = tbn * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("normal = tbn_fixed * normal_tangent;", "normal = photon_smooth_tbn * normal_tangent;")
    water_fsh = water_fsh.replace("tbn[2],", "photon_smooth_tbn[2],")
    water_fsh = water_fsh.replace("dot(tbn[2], direction_world)", "dot(photon_smooth_tbn[2], direction_world)")

    files[SOLID] = solid.encode("utf-8")
    files[WATER_FSH] = water_fsh.encode("utf-8")
    files[WATER_VSH] = water_vsh.encode("utf-8")
    for path, wrapper in wrappers.items():
        files[path] = wrapper.encode("utf-8")
    return files


def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input Photon ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must be different.")

    actual_sha1 = sha1_file(source)
    if actual_sha1 != EXPECTED_SHA1:
        raise ValueError(
            "This builder only accepts the clean official Photon v1.4 archive. "
            f"Expected SHA-1 {EXPECTED_SHA1}, got {actual_sha1}."
        )

    with zipfile.ZipFile(source, "r") as src:
        files = {info.filename: src.read(info.filename) for info in src.infolist() if not info.is_dir()}
        original_files = dict(files)
        patched = patch_shader_sources(files)
        changed = {path for path in patched if patched[path] != original_files[path]}
        expected = {SOLID, WATER_FSH, WATER_VSH, *TERRAIN_WRAPPERS}
        if changed != expected:
            raise RuntimeError(f"Unexpected changed-file set: {sorted(changed)}")

        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                if info.is_dir():
                    dst.writestr(info, b"")
                else:
                    dst.writestr(info, patched[info.filename])

    with zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}.")
        solid = result.read(SOLID).decode("utf-8")
        water_fsh = result.read(WATER_FSH).decode("utf-8")
        water_vsh = result.read(WATER_VSH).decode("utf-8")
        wrapper_text = "\n".join(result.read(path).decode("utf-8") for path in TERRAIN_WRAPPERS)

        required = [
            "whitecap_wash(base_color);",
            "#define whitecap_wash(c) photon_whitecap_wash_noop(c)",
            "layout(location = 0) out vec4 fragment_color;",
            "layout(location = 1) out vec4 refraction_data;",
            "flat out mat3 tbn; // Keep the face frame flat for water projection and top/side classification.",
            "out vec3 photon_water_normal; // Whitecap's per-vertex tilt, smoothly interpolated for lighting.",
            "out vec3 photon_water_tangent; // The matching per-vertex tangent, for a stable smooth shading frame.",
            "in vec3 photon_water_normal;",
            "in vec3 photon_water_tangent;",
            "photon_water_normal = tbn[2];",
            "photon_water_tangent = tbn[0];",
            "mat3 photon_smooth_tbn = tbn;",
            "photon_smooth_tbn = mat3(smooth_tangent, smooth_bitangent, smooth_normal);",
            "#define PHOTON_WHITECAP_GROUND",
        ]
        joined = solid + "\n" + water_fsh + "\n" + water_vsh + "\n" + wrapper_text
        missing = [needle for needle in required if needle not in joined]
        if missing:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Post-write checks failed; missing: {missing}")

        if solid.index("whitecap_wash(base_color);") > solid.index(WASH_PACK_ANCHOR):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Whitecap wash is not before the packed G-buffer write.")
        if "gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);" not in solid:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Packed G-buffer write was removed.")
        if any("colortex17" in result.read(path).decode("utf-8", "replace") for path in [SOLID, WATER_FSH, WATER_VSH]):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Unexpected extra render target reference.")

    print(f"Compatibility archive written to: {destination}")
    print("Changed files:")
    print(f"- {SOLID}: washes base_color before Photon packs its G-buffer; neutralizes Whitecap's appended post-main wash.")
    for path in TERRAIN_WRAPPERS:
        print(f"- {path}: scopes the pre-pack wash to the Whitecap terrain program only.")
    print(f"- {WATER_VSH}: exports Whitecap's per-vertex water normal/tangent as smooth varyings.")
    print(f"- {WATER_FSH}: uses the smooth frame for shading while preserving the flat mapping frame; remaps foam to fragment_color.")
    print("No extra render targets are allocated; Voxy/LoD targets remain untouched.")
    print("Static ZIP/source checks passed. In-game compile and visual checks are still required.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Clean official Photon v1.4 ZIP")
    parser.add_argument("output_zip", type=Path, help="Patched ZIP output path")
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
