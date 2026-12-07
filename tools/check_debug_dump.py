#!/usr/bin/env python3
"""Check which Photon output Whitecap actually modified in a diagnostic ZIP."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

OUTPUT_RE = re.compile(
    r"(?m)^\s*layout\s*\(\s*location\s*=\s*(\d+)\s*\)\s*out\s+vec4\s+(\w+)\s*;"
)
FOAM_RE = re.compile(r"whitecap_foam\s*\(\s*(\w+)\s*\)\s*;")
PACK_RE = re.compile(r"Using shaderpack:\s*(.+)$", re.MULTILINE)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump_zip", type=Path, help="ZIP containing whitecap-debug/ and latest.log")
    args = parser.parse_args()

    try:
        with zipfile.ZipFile(args.dump_zip) as archive:
            names = archive.namelist()
            frag_name = next(
                (n for n in names if n.endswith("The_shader_pack_s_water.frag")),
                None,
            )
            log_name = next((n for n in names if n.endswith("latest.log")), None)
            if not frag_name:
                raise ValueError("The water fragment dump was not found.")
            shader = archive.read(frag_name).decode("utf-8", "replace")
            log = archive.read(log_name).decode("utf-8", "replace") if log_name else ""

        outputs = {int(location): name for location, name in OUTPUT_RE.findall(shader)}
        foam_calls = FOAM_RE.findall(shader)
        if not foam_calls:
            raise ValueError("No injected whitecap_foam(...) call was found.")
        foam_target = foam_calls[-1]
        selected = PACK_RE.findall(log)
        selected_pack = selected[-1].strip() if selected else "not found in latest.log"

        print(f"Shaderpack in latest.log: {selected_pack}")
        print(f"Water fragment outputs: {outputs}")
        print(f"Whitecap foam target: {foam_target}")

        if outputs.get(0) == "fragment_color" and foam_target == "fragment_color":
            print("PASS: Whitecap modifies the water colour output, not the refraction payload.")
            return 0

        print("FAIL: Whitecap is not modifying fragment_color.")
        print("Expected location 0 = fragment_color and whitecap_foam(fragment_color).")
        if selected_pack.lower() == "photon_v1.4.zip":
            print("NOTE: latest.log shows the original Photon v1.4 archive was selected.")
        return 1

    except (OSError, zipfile.BadZipFile, ValueError, StopIteration) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
