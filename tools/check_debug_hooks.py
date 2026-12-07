#!/usr/bin/env python3
"""Verify Whitecap terrain/water hook state from a runtime shader dump ZIP."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path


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

        terrain_hook = bool(re.search(r"whitecap_wash\s*\(\s*gbuffer_data_0\s*\)\s*;", terrain))
        water_target = re.findall(r"whitecap_foam\s*\(\s*(\w+)\s*\)\s*;", water)
        pack = "not included"
        if log:
            matches = re.findall(r"Using shaderpack:\s*(.+)", log, flags=re.IGNORECASE)
            if matches:
                pack = matches[-1].strip()

        print(f"Shaderpack from latest.log: {pack}")
        print(f"Terrain hook whitecap_wash(gbuffer_data_0): {'PRESENT' if terrain_hook else 'ABSENT'}")
        print(f"Water foam target: {water_target[-1] if water_target else 'NOT FOUND'}")

        if terrain_hook:
            print("Terrain opt-out did not take effect in the generated terrain fragment shader.")
        else:
            print("Terrain opt-out is active in the generated terrain fragment shader.")

        if water_target and water_target[-1] == "fragment_color":
            print("Water foam targets the visible colour output.")
        elif water_target:
            print("Water foam targets a different output; inspect this shader before proceeding.")
        else:
            print("No Whitecap water foam call was found.")

        if not log:
            print("WARNING: latest.log is missing; the selected shaderpack could not be verified.")

        return 0
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
