#!/usr/bin/env python3
"""Build a one-setting smooth-water diagnostic from the working Photon/Whitecap v6 archive."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_V6_SHA1 = "87b98d309e8e55b046bf58dc627eb1868720986b"
SETTINGS = "shaders/settings.glsl"

OLD = "  #define WATER_DISPLACEMENT\n"
NEW = "//#define WATER_DISPLACEMENT // Whitecap owns water vertex displacement in this compatibility profile.\n"
WATER_WAVES = "  #define WATER_WAVES\n"


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input v6 ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must differ.")

    actual = sha1_file(source)
    if actual != EXPECTED_V6_SHA1:
        raise ValueError(
            "This diagnostic builder requires the exact working v6 archive. "
            f"Expected SHA-1 {EXPECTED_V6_SHA1}, got {actual}."
        )

    with zipfile.ZipFile(source, "r") as src:
        try:
            settings = src.read(SETTINGS).decode("utf-8")
            terrain = src.read("shaders/program/gbuffers_all_solid.fsh").decode("utf-8")
            water_fsh = src.read("shaders/program/gbuffers_all_translucent.fsh").decode("utf-8")
            water_vsh = src.read("shaders/program/gbuffers_all_translucent.vsh").decode("utf-8")
        except KeyError as exc:
            raise ValueError(f"Required Photon file is missing: {exc}") from exc

        if settings.count(OLD) != 1:
            raise ValueError("Expected exactly one enabled WATER_DISPLACEMENT setting.")
        if settings.count(WATER_WAVES) != 1:
            raise ValueError("Photon WATER_WAVES must remain enabled in this test.")
        if "whitecap_ground_color" not in terrain:
            raise ValueError("Input does not contain the working v6 terrain colour adapter.")
        if "photon_water_normal" not in water_fsh or "photon_water_normal" not in water_vsh:
            raise ValueError("Input does not contain the v6 smooth water normal varyings.")

        patched = settings.replace(OLD, NEW, 1)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in src.infolist():
                data = b"" if info.is_dir() else src.read(info.filename)
                if info.filename == SETTINGS:
                    data = patched.encode("utf-8")
                dst.writestr(info, data)

    with zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC check failed at {bad}.")
        final_settings = result.read(SETTINGS).decode("utf-8")
        if OLD in final_settings or NEW not in final_settings:
            destination.unlink(missing_ok=True)
            raise RuntimeError("WATER_DISPLACEMENT was not disabled.")
        if WATER_WAVES not in final_settings:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Photon WATER_WAVES was not preserved.")
        for path in ("shaders/program/gbuffers_all_solid.fsh",
                     "shaders/program/gbuffers_all_translucent.fsh",
                     "shaders/program/gbuffers_all_translucent.vsh"):
            if result.read(path) != zipfile.ZipFile(source, "r").read(path):
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Unexpected shader source change: {path}")

    print(f"Diagnostic archive written to: {destination}")
    print("Changed only shaders/settings.glsl.")
    print("Disabled: Photon WATER_DISPLACEMENT (secondary vertex geometry wave).")
    print("Preserved: Whitecap vertex displacement, Photon WATER_WAVES, WATER_PARALLAX, and v6 compatibility GLSL.")
    print("ZIP CRC and structural checks passed; in-game appearance remains to be tested.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Working Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip")
    parser.add_argument("output_zip", type=Path, help="Smooth-water diagnostic output ZIP")
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
