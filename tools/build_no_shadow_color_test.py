#!/usr/bin/env python3
"""Build a diagnostic Photon v1.4 archive with Whitecap mapping fixed and colour shadows disabled."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
WATER_SHADER = "shaders/program/gbuffers_all_translucent.fsh"
SETTINGS = "shaders/settings.glsl"

OLD_BLOCK = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 refraction_data;
layout(location = 1) out vec4 fragment_color;

/* RENDERTARGETS: 3,13 */
#else"""

NEW_BLOCK = """#ifdef PROGRAM_GBUFFERS_WATER
layout(location = 0) out vec4 fragment_color;
layout(location = 1) out vec4 refraction_data;

/* RENDERTARGETS: 13,3 */
#else"""

DISABLE_BLOCK = """
// Whitecap diagnostic: temporarily disable Photon coloured shadows and coloured light shafts.
#undef SHADOW_COLOR
#undef AIR_FOG_COLORED_LIGHT_SHAFTS
"""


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

    actual = sha1_file(source)
    if actual != EXPECTED_SHA1:
        raise ValueError(f"Expected clean official Photon v1.4 SHA-1 {EXPECTED_SHA1}; got {actual}.")

    with zipfile.ZipFile(source, "r") as src:
        try:
            shader = src.read(WATER_SHADER).decode("utf-8")
            settings = src.read(SETTINGS).decode("utf-8")
        except KeyError as exc:
            raise ValueError(f"Required Photon file missing: {exc}") from exc

        if NEW_BLOCK in shader or "Whitecap diagnostic:" in settings:
            raise ValueError("This input already contains one of the diagnostic changes.")
        if shader.count(OLD_BLOCK) != 1:
            raise ValueError("The water shader does not match the expected clean Photon v1.4 source.")
        if "SHADOW_COLOR" not in settings:
            raise ValueError("SHADOW_COLOR option was not found in Photon settings.")

        patched_shader = shader.replace(OLD_BLOCK, NEW_BLOCK, 1)
        patched_settings = settings.rstrip() + DISABLE_BLOCK

        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                if info.is_dir():
                    dst.writestr(info, b"")
                elif info.filename == WATER_SHADER:
                    dst.writestr(info, patched_shader.encode("utf-8"))
                elif info.filename == SETTINGS:
                    dst.writestr(info, patched_settings.encode("utf-8"))
                else:
                    dst.writestr(info, src.read(info.filename))

    with zipfile.ZipFile(destination, "r") as result:
        if result.testzip() is not None:
            destination.unlink(missing_ok=True)
            raise RuntimeError("ZIP CRC validation failed.")
        final_shader = result.read(WATER_SHADER).decode("utf-8")
        final_settings = result.read(SETTINGS).decode("utf-8")
        if NEW_BLOCK not in final_shader or OLD_BLOCK in final_shader:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Whitecap output mapping verification failed.")
        if "#undef SHADOW_COLOR" not in final_settings or "#undef AIR_FOG_COLORED_LIGHT_SHAFTS" not in final_settings:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Diagnostic feature-disable verification failed.")

    print(f"Diagnostic archive written to: {destination}")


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
