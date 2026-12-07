#!/usr/bin/env python3
"""Build a Whitecap geometry-lift diagnostic from the working Photon v1.4 v6 ZIP.

This test keeps Whitecap's per-vertex normal tilt and fragment foam, but restores
water vertices to the pre-Whitecap Y position before Photon's own vertex animation.
It is intended for Whitecap 2.4.2's Iris integration with shader-pack foam enabled.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_V6_SHA1 = "87b98d309e8e55b046bf58dc627eb1868720986b"
WATER_VERTEX = "shaders/program/gbuffers_all_translucent.vsh"
SETTINGS = "shaders/settings.glsl"

ANCHOR = "    position_scene = position_scene + cameraPosition; // To world space\n"
INSERT = """    position_scene = position_scene + cameraPosition; // To world space
#if defined PROGRAM_GBUFFERS_WATER
    // Whitecap saves the undisturbed vertex in whitecap_vRel before lifting it.
    // Remove only its geometric height change; keep the animated normal and foam varyings.
    if (whitecap_vRec.w > 0.5) {
        position_scene.y = whitecap_vRel.y + cameraPosition.y;
    }
#endif
"""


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
            "This test requires the exact working v6 archive. "
            f"Expected SHA-1 {EXPECTED_V6_SHA1}, got {actual}."
        )

    with zipfile.ZipFile(source, "r") as src:
        try:
            vertex = src.read(WATER_VERTEX).decode("utf-8")
            settings = src.read(SETTINGS).decode("utf-8")
            water_fsh = src.read("shaders/program/gbuffers_all_translucent.fsh").decode("utf-8")
            terrain_fsh = src.read("shaders/program/gbuffers_all_solid.fsh").decode("utf-8")
        except KeyError as exc:
            raise ValueError(f"Required Photon file is missing: {exc}") from exc

        if vertex.count(ANCHOR) != 1:
            raise ValueError("Expected exactly one world-position insertion point in the water vertex shader.")
        if "#define WATER_DISPLACEMENT" not in settings:
            raise ValueError("Expected the original Photon WATER_DISPLACEMENT setting to remain enabled.")
        if "#define WATER_WAVES" not in settings:
            raise ValueError("Expected Photon WATER_WAVES to remain enabled.")
        if "whitecap_ground_color" not in terrain_fsh:
            raise ValueError("Input does not contain the working v6 terrain colour adapter.")
        if "photon_water_normal" not in vertex or "photon_water_normal" not in water_fsh:
            raise ValueError("Input does not contain the v6 smooth water normal varyings.")

        patched_vertex = vertex.replace(ANCHOR, INSERT, 1)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as dst:
            for info in src.infolist():
                data = b"" if info.is_dir() else src.read(info.filename)
                if info.filename == WATER_VERTEX:
                    data = patched_vertex.encode("utf-8")
                dst.writestr(info, data)

    with zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"ZIP CRC validation failed at {bad}.")
        if result.read(WATER_VERTEX).decode("utf-8").count(INSERT) != 1:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Whitecap geometry restore hook was not written exactly once.")
        if result.read(SETTINGS) != settings.encode("utf-8"):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Unexpected settings change: this test must preserve Photon defaults.")

    print(f"Diagnostic ZIP written: {destination}")
    print("Changed only shaders/program/gbuffers_all_translucent.vsh.")
    print("Whitecap vertex height lift: suppressed on lifted water vertices.")
    print("Preserved: Whitecap normal tilt and foam varyings; Photon WATER_DISPLACEMENT, WATER_WAVES, and v6 compatibility GLSL.")
    print("ZIP CRC and structural checks passed. In-game rendering still needs verification.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Exact working Photon v1.4 v6 ZIP")
    parser.add_argument("output_zip", type=Path, help="Output v8 diagnostic ZIP")
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
