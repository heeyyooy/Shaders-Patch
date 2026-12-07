#!/usr/bin/env python3
"""Verify a runtime Whitecap dump from Photon_Whitecap_Compatibility_Fix_v5."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

EXPECTED_PACK = "Photon_v1.4_Whitecap_Compatibility_Fix_v5.zip"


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
            raise ValueError("Terrain fragment, water fragment, and water vertex dumps are all required.")

        selected = "not verifiable (latest.log missing)"
        carry_wash = False
        if log:
            packs = re.findall(r"Using shaderpack:\s*(.+)", log, flags=re.IGNORECASE)
            if packs:
                selected = packs[-1].strip()
            carry_wash = "The shader pack's beaches carry the wash." in log

        manual_wash = "whitecap_wash(base_color);" in terrain
        pack_index = terrain.find("gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);")
        manual_index = terrain.find("whitecap_wash(base_color);")
        macro_index = terrain.find("#define whitecap_wash(c) photon_whitecap_wash_noop(c)")
        wrapper_index = terrain.rfind("whitecap_wash(gbuffer_data_0);")
        macro_order = (
            manual_index >= 0
            and pack_index >= 0
            and manual_index < pack_index
            and macro_index > pack_index
            and wrapper_index > macro_index
        )
        foam_targets = re.findall(r"whitecap_foam\s*\(\s*(\w+)\s*\)\s*;", water_fsh)
        has_smooth_varyings = (
            "out vec3 photon_water_normal" in water_vsh
            and "out vec3 photon_water_tangent" in water_vsh
            and "in vec3 photon_water_normal" in water_fsh
            and "in vec3 photon_water_tangent" in water_fsh
            and "photon_smooth_tbn" in water_fsh
        )

        print(f"Selected shaderpack: {selected}")
        print(f"Whitecap reports beach wash active: {'YES' if carry_wash else 'NO / NOT FOUND'}")
        print(f"Pre-pack wash on base_color: {'PRESENT' if manual_wash else 'MISSING'}")
        print(f"Wash-before-pack / no-op-after-pack macro order: {'PASS' if macro_order else 'FAIL'}")
        print(f"Water foam target: {foam_targets[-1] if foam_targets else 'NOT FOUND'}")
        print(f"Smooth Whitecap water normal/tangent varyings: {'PRESENT' if has_smooth_varyings else 'MISSING'}")

        pack_ok = selected.lower().endswith(EXPECTED_PACK.lower())
        foam_ok = bool(foam_targets) and foam_targets[-1] == "fragment_color"
        all_ok = pack_ok and carry_wash and manual_wash and macro_order and foam_ok and has_smooth_varyings
        print("PASS: runtime dump contains the compatibility hooks expected from v5." if all_ok else
              "FAIL: the runtime dump does not yet confirm every v5 compatibility hook.")
        return 0 if all_ok else 1
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
