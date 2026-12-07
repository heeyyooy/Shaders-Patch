#!/usr/bin/env python3
"""Verify whether Whitecap actually suppressed its terrain wash hook in a runtime shader dump ZIP."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

OUT0 = re.compile(
    r"layout\s*\(\s*location\s*=\s*0\s*\)\s*out\s+"
    r"(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+(\w+)\s*;"
)
OUT_ANY = re.compile(
    r"(?m)^\s*out\s+(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+(\w+)\s*;"
)
INDEXED_GBUFFER0 = re.compile(
    r"layout\s*\(\s*location\s*=\s*0\s*,\s*index\s*=\s*0\s*\)"
    r"\s*out\s+(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+gbuffer_data_0\s*;"
)


def read_suffix(archive: zipfile.ZipFile, suffix: str) -> str | None:
    name = next((name for name in archive.namelist() if name.endswith(suffix)), None)
    if name is None:
        return None
    return archive.read(name).decode("utf-8", "replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump_zip", type=Path, help="ZIP with whitecap-debug/ shader files and latest.log")
    args = parser.parse_args()

    try:
        with zipfile.ZipFile(args.dump_zip) as archive:
            terrain = read_suffix(archive, "The_shader_pack_s_terrain.frag")
            water = read_suffix(archive, "The_shader_pack_s_water.frag")
            log = read_suffix(archive, "latest.log")

        if terrain is None or water is None:
            raise ValueError("Both terrain and water fragment dumps are required.")

        terrain_hook = bool(re.search(
            r"whitecap_wash\s*\(\s*gbuffer_data_0\s*\)\s*;", terrain
        ))
        water_targets = re.findall(
            r"whitecap_foam\s*\(\s*(\w+)\s*\)\s*;", water
        )
        selected_pack = "not verifiable (latest.log missing)"
        no_wash_log = False
        if log:
            matches = re.findall(
                r"Using shaderpack:\s*(.+)", log, flags=re.IGNORECASE
            )
            if matches:
                selected_pack = matches[-1].strip()
            no_wash_log = bool(re.search(
                r"not shaped the way this Whitecap knows: no wash on its beaches",
                log, flags=re.IGNORECASE
            ))

        output0 = OUT0.search(terrain)
        output_any = OUT_ANY.search(terrain)
        indexed_output = bool(INDEXED_GBUFFER0.search(terrain))

        print(f"Shaderpack from latest.log: {selected_pack}")
        print(f"Terrain packed G-buffer declaration has index=0: {indexed_output}")
        print(f"Whitecap terrain wash call: {'PRESENT' if terrain_hook else 'ABSENT'}")
        print(f"Whitecap no-wash log message: {'PRESENT' if no_wash_log else 'ABSENT'}")
        print(f"Whitecap water foam target: {water_targets[-1] if water_targets else 'NOT FOUND'}")
        print(f"Whitecap output matcher: OUT0={output0.group(1) if output0 else 'no match'}, "
              f"OUT_ANY={output_any.group(1) if output_any else 'no match'}")

        passed = (
            not terrain_hook
            and no_wash_log
            and indexed_output
            and output0 is None
            and output_any is None
            and bool(water_targets)
            and water_targets[-1] == "fragment_color"
        )
        print("PASS: terrain hook is suppressed and water foam still targets fragment_color." if passed
              else "FAIL: expected terrain opt-out was not confirmed in the generated runtime shader.")
        if not log:
            print("WARNING: latest.log is missing; selected pack and Whitecap status cannot be verified.")
        return 0 if passed else 1

    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
