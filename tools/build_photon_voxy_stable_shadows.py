#!/usr/bin/env python3
"""Patch Photon v1.4 so Voxy shadow-boundary dithering is anchored in world space."""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

VERTEX_PATH = "shaders/program/shadow.vsh"
FRAGMENT_PATH = "shaders/program/shadow.fsh"

VERTEX_DECL_ANCHOR = "flat out vec3 tint;\n"
VERTEX_POSITION_ANCHOR = """    pos = pos - cameraPosition;

#ifdef WATER_CAUSTICS
    scene_pos = pos;
#endif
"""

VERTEX_DECL = """flat out vec3 tint;

#if defined VOXY && !defined PROGRAM_SHADOW_ENTITIES
out vec3 photon_voxy_shadow_world_pos;
#endif
"""

VERTEX_POSITION = """    pos = pos - cameraPosition;

#if defined VOXY && !defined PROGRAM_SHADOW_ENTITIES
    // Keep an absolute world-space position for temporally stable shadow dithering.
    photon_voxy_shadow_world_pos = pos + cameraPosition;
#endif

#ifdef WATER_CAUSTICS
    scene_pos = pos;
#endif
"""

FRAGMENT_INPUT_ANCHOR = "flat in vec3 tint;\n"
FRAGMENT_MAIN_ANCHOR = "void main() {\n"

FRAGMENT_INPUTS_AND_FUNCTIONS = """flat in vec3 tint;

#ifdef VOXY
#if !defined PROGRAM_SHADOW_ENTITIES
in vec3 photon_voxy_shadow_world_pos;
uniform float voxyLodBoundaryFadeStart;
uniform float voxyLodBoundaryFadeEnd;
#endif

// This function name also marks Photon as owning its shadow-boundary fade,
// preventing Voxy from injecting a screen-space gl_FragCoord Bayer pattern.
float photon_voxy_shadow_boundary_distance(vec3 relative_position) {
    return length(relative_position.xz);
}

const int photon_voxy_shadow_bayer_8x8[64] = int[](
     0, 48, 12, 60,  3, 51, 15, 63,
    32, 16, 44, 28, 35, 19, 47, 31,
     8, 56,  4, 52, 11, 59,  7, 55,
    40, 24, 36, 20, 43, 27, 39, 23,
     2, 50, 14, 62,  1, 49, 13, 61,
    34, 18, 46, 30, 33, 17, 45, 29,
    10, 58,  6, 54,  9, 57,  5, 53,
    42, 26, 38, 22, 41, 25, 37, 21
);

float photon_voxy_shadow_stable_dither(vec3 world_position) {
    // 8x8 Bayer cells are locked to world space (1/8 block per cell),
    // not to shadow-map pixels, so camera motion cannot make the pattern shimmer.
    ivec2 cell = ivec2(floor(world_position.xz * 8.0));
    ivec2 pattern = cell & ivec2(7);
    return (float(photon_voxy_shadow_bayer_8x8[pattern.y * 8 + pattern.x]) + 0.5)
        * (1.0 / 64.0);
}
#endif
"""

FRAGMENT_MAIN = """void main() {
#if defined VOXY && !defined PROGRAM_SHADOW_ENTITIES
    if (voxyLodBoundaryFadeEnd > voxyLodBoundaryFadeStart) {
        vec3 relative_position = photon_voxy_shadow_world_pos - cameraPosition;
        float boundary_distance = photon_voxy_shadow_boundary_distance(relative_position);
        float fade_coverage = smoothstep(
            voxyLodBoundaryFadeStart,
            voxyLodBoundaryFadeEnd,
            boundary_distance
        );
        if (photon_voxy_shadow_stable_dither(photon_voxy_shadow_world_pos) < fade_coverage) {
            discard;
        }
    }
#endif
"""


def patch_text(text: str, anchor: str, replacement: str, label: str) -> str:
    count = text.count(anchor)
    if count != 1:
        raise ValueError(f"Expected exactly one {label} anchor, found {count}")
    return text.replace(anchor, replacement, 1)


def patch_archive(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output archives must be different")

    with zipfile.ZipFile(source, "r") as src:
        names = set(src.namelist())
        for required in (VERTEX_PATH, FRAGMENT_PATH):
            if required not in names:
                raise ValueError(f"Photon archive is missing {required}")

        vertex = src.read(VERTEX_PATH).decode("utf-8")
        fragment = src.read(FRAGMENT_PATH).decode("utf-8")

        marker = "photon_voxy_shadow_boundary_distance"
        if marker in vertex or marker in fragment:
            raise ValueError("Photon already contains the world-stable Voxy shadow fix")

        patched_vertex = patch_text(
            vertex, VERTEX_DECL_ANCHOR, VERTEX_DECL, "vertex varying declaration"
        )
        patched_vertex = patch_text(
            patched_vertex, VERTEX_POSITION_ANCHOR, VERTEX_POSITION,
            "world-position varying assignment"
        )
        patched_fragment = patch_text(
            fragment, FRAGMENT_INPUT_ANCHOR, FRAGMENT_INPUTS_AND_FUNCTIONS,
            "fragment varying declaration"
        )
        patched_fragment = patch_text(
            patched_fragment, FRAGMENT_MAIN_ANCHOR, FRAGMENT_MAIN,
            "fragment main entry point"
        )

        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                if info.is_dir():
                    dst.writestr(info, b"")
                elif info.filename == VERTEX_PATH:
                    dst.writestr(info, patched_vertex.encode("utf-8"))
                elif info.filename == FRAGMENT_PATH:
                    dst.writestr(info, patched_fragment.encode("utf-8"))
                else:
                    dst.writestr(info, src.read(info.filename))

    with zipfile.ZipFile(source, "r") as original, zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}")
        changed = []
        for name in original.namelist():
            if original.read(name) != result.read(name):
                changed.append(name)
        expected = sorted((VERTEX_PATH, FRAGMENT_PATH))
        if sorted(changed) != expected:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Unexpected modified files: {changed}")
        check_vertex = result.read(VERTEX_PATH).decode("utf-8")
        check_fragment = result.read(FRAGMENT_PATH).decode("utf-8")
        for required in (
            "photon_voxy_shadow_world_pos",
            "voxyLodBoundaryFadeStart",
            "voxyLodBoundaryFadeEnd",
        ):
            if required not in check_vertex + check_fragment:
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Missing expected Voxy shadow code: {required}")
        if "gl_FragCoord" in check_fragment:
            fade_code = check_fragment.split("void main() {", 1)[1].split("#endif", 1)[0]
            if "gl_FragCoord" in fade_code:
                destination.unlink(missing_ok=True)
                raise RuntimeError("The Voxy shadow fade is still screen-space")

    print(f"Patched archive: {destination}")
    print(f"SHA-256: {hashlib.sha256(destination.read_bytes()).hexdigest()}")
    print(f"Modified files: {', '.join(expected)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path)
    parser.add_argument("output_zip", type=Path)
    args = parser.parse_args()
    try:
        patch_archive(args.input_zip, args.output_zip)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
