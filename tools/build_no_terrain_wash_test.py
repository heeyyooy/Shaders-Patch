#!/usr/bin/env python3
"""Build a diagnostic Photon v1.4 archive that disables Whitecap's Overworld terrain wash hook at its actual program source."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
WATER_SHADER = "shaders/program/gbuffers_all_translucent.fsh"
TERRAIN_PROGRAM = "shaders/program/gbuffers_all_solid.fsh"
OLD_WATER = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 refraction_data;
layout(location = 1) out vec4 fragment_color;

/* RENDERTARGETS: 3,13 */
#else"""
NEW_WATER = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 fragment_color;
layout(location = 1) out vec4 refraction_data;

/* RENDERTARGETS: 13,3 */
#else"""
MARKER = "/* whitecap:foreign */"
INCLUDE_ANCHOR = '#include "/include/global.glsl"\n'


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must be different.")

    actual_sha1 = sha1_file(source)
    if actual_sha1 != EXPECTED_SHA1:
        raise ValueError(
            f"Expected clean official Photon v1.4 SHA-1 {EXPECTED_SHA1}, got {actual_sha1}."
        )

    with zipfile.ZipFile(source, "r") as src:
        water = src.read(WATER_SHADER).decode("utf-8")
        terrain = src.read(TERRAIN_PROGRAM).decode("utf-8")

        if water.count(OLD_WATER) != 1:
            raise ValueError("Photon water shader does not match the expected clean v1.4 layout.")
        if MARKER in terrain:
            raise ValueError("Whitecap marker is already present in the terrain program.")
        if terrain.count(INCLUDE_ANCHOR) != 1 or "void main()" not in terrain:
            raise ValueError("Photon terrain program does not match the expected v1.4 structure.")

        patched_water = water.replace(OLD_WATER, NEW_WATER, 1)
        # Whitecap's Iris hook receives the shared program source containing main(),
        # not the world0 wrapper which only includes this file.
        patched_terrain = terrain.replace(
            INCLUDE_ANCHOR, INCLUDE_ANCHOR + "\n" + MARKER + "\n", 1
        )

        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                if info.is_dir():
                    dst.writestr(info, b"")
                elif info.filename == WATER_SHADER:
                    dst.writestr(info, patched_water.encode("utf-8"))
                elif info.filename == TERRAIN_PROGRAM:
                    dst.writestr(info, patched_terrain.encode("utf-8"))
                else:
                    dst.writestr(info, src.read(info.filename))

    with zipfile.ZipFile(destination, "r") as result:
        if result.testzip() is not None:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Output ZIP CRC validation failed.")
        final_water = result.read(WATER_SHADER).decode("utf-8")
        final_terrain = result.read(TERRAIN_PROGRAM).decode("utf-8")
        if NEW_WATER not in final_water or OLD_WATER in final_water or MARKER not in final_terrain:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Post-write verification failed.")

    print(f"Diagnostic archive written to: {destination}")
    print(f"Changed: {WATER_SHADER} and {TERRAIN_PROGRAM}.")
    print("The marker is placed in the shared terrain program source consumed by Whitecap.")
    print("Photon shadow settings and water displacement/foam hooks are unchanged.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Clean official Photon v1.4 ZIP")
    parser.add_argument("output_zip", type=Path, help="Diagnostic output ZIP")
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
