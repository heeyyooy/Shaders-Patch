#!/usr/bin/env python3
"""Build a diagnostic Photon v1.4 archive that disables only Whitecap's Overworld terrain wash hook."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
WATER_SHADER = "shaders/program/gbuffers_all_translucent.fsh"
TERRAIN_ENTRY = "shaders/world0/gbuffers_terrain.fsh"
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
        terrain = src.read(TERRAIN_ENTRY).decode("utf-8")

        if water.count(OLD_WATER) != 1:
            raise ValueError("Photon water shader does not match the expected clean v1.4 layout.")
        if MARKER in terrain:
            raise ValueError("Whitecap marker is already present in the terrain wrapper.")

        patched_water = water.replace(OLD_WATER, NEW_WATER, 1)
        patched_terrain = terrain.replace(
            "#define fsh\n", "#define fsh\n" + MARKER + "\n", 1
        )
        if patched_terrain == terrain:
            raise ValueError("Could not find terrain wrapper insertion point.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                if info.is_dir():
                    dst.writestr(info, b"")
                elif info.filename == WATER_SHADER:
                    dst.writestr(info, patched_water.encode("utf-8"))
                elif info.filename == TERRAIN_ENTRY:
                    dst.writestr(info, patched_terrain.encode("utf-8"))
                else:
                    dst.writestr(info, src.read(info.filename))

    with zipfile.ZipFile(destination, "r") as result:
        if result.testzip() is not None:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Output ZIP CRC validation failed.")
        final_water = result.read(WATER_SHADER).decode("utf-8")
        final_terrain = result.read(TERRAIN_ENTRY).decode("utf-8")
        if NEW_WATER not in final_water or OLD_WATER in final_water or MARKER not in final_terrain:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Post-write verification failed.")

    print(f"Diagnostic archive written to: {destination}")
    print("Changed: water output mapping and Overworld terrain Whitecap fragment-hook marker.")
    print("Unchanged: Photon shadow settings; water vertex/fragment hooks; other dimensions.")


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
