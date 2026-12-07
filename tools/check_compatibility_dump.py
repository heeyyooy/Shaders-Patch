#!/usr/bin/env python3
"""Verify the runtime GLSL dump produced by Photon v1.4 Whitecap Compatibility Fix v6."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

EXPECTED_PACK = "Photon_v1.4_Whitecap_Compatibility_Fix_v6.zip"


def read_suffix(archive: zipfile.ZipFile, suffix: str) -> str | None:
    name = next((name for name in archive.namelist() if name.endswith(suffix)), None)
    if name is None:
        return None
    return archive.read(name).decode("utf-8", "replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump_zip", type=Path, help="ZIP containing whitecap-debug/ and latest.log")
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.dump_zip) as archive:
            terrain = read_suffix(archive, "The_shader_pack_s_terrain.frag")
            water_fsh = read_suffix(archive, "The_shader_pack_s_water.frag")
            water_vsh = read_suffix(archive, "The_shader_pack_s_water.vert")
            log = read_suffix(archive, "latest.log")

        if terrain is None or water_fsh is None or water_vsh is None:
            raise ValueError("Terrain fragment, water fragment, and water vertex dumps are required.")

        selected = "not verifiable (latest.log missing)"
        carry_wash = False
        if log:
            packs = re.findall(r"Using shaderpack:\s*(.+)", log, flags=re.IGNORECASE)
            if packs:
                selected = packs[-1].strip()
            carry_wash = "The shader pack's beaches carry the wash." in log

        output0 = re.search(
            r"layout\s*\(\s*location\s*=\s*0\s*\)\s*out\s+vec4\s+(\w+)\s*;",
            terrain,
        )
        wash_calls = re.findall(r"whitecap_wash\s*\(\s*(\w+)\s*\)\s*;", terrain)
        packed_call = bool(re.search(r"whitecap_wash\s*\(\s*gbuffer_data_0\s*\)", terrain))
        foam_calls = re.findall(r"whitecap_foam\s*\(\s*(\w+)\s*\)\s*;", water_fsh)
        smooth_varyings = (
            "out vec3 photon_water_normal" in water_vsh
            and "out vec3 photon_water_tangent" in water_vsh
            and "in vec3 photon_water_normal" in water_fsh
            and "in vec3 photon_water_tangent" in water_fsh
            and "photon_smooth_tbn" in water_fsh
        )

        print(f"Selected shaderpack: {selected}")
        print(f"Terrain location-0 output: {output0.group(1) if output0 else 'NOT FOUND'}")
        print(f"Whitecap terrain wash target: {wash_calls[-1] if wash_calls else 'NOT FOUND'}")
        print(f"Whitecap reports beach wash active: {'YES' if carry_wash else 'NO / NOT FOUND'}")
        print(f"Packed G-buffer washed directly: {'YES (ERROR)' if packed_call else 'NO'}")
        print(f"Water foam target: {foam_calls[-1] if foam_calls else 'NOT FOUND'}")
        print(f"Smooth water normal/tangent varyings: {'PRESENT' if smooth_varyings else 'MISSING'}")

        pack_ok = selected.lower().endswith(EXPECTED_PACK.lower())
        terrain_ok = bool(output0 and output0.group(1) == "whitecap_ground_color")
        wash_ok = bool(wash_calls and wash_calls[-1] == "whitecap_ground_color")
        water_ok = bool(foam_calls and foam_calls[-1] == "fragment_color")
        all_ok = pack_ok and carry_wash and terrain_ok and wash_ok and not packed_call and water_ok and smooth_varyings
        print("PASS: generated sources match the v6 compatibility adapter." if all_ok else
              "FAIL: the runtime dump does not confirm every v6 compatibility hook.")
        return 0 if all_ok else 1

    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
