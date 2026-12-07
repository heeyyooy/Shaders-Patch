#!/usr/bin/env python3
"""Apply the Whitecap 2.4.2 compatibility patch to the official Photon v1.4 ZIP."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA1 = "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe"
TARGET = "shaders/program/gbuffers_all_translucent.fsh"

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


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def apply_patch(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Input ZIP not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must be different.")

    actual_sha1 = sha1_file(source)
    if actual_sha1 != EXPECTED_SHA1:
        raise ValueError(
            "Unsupported Photon archive. This patch is pinned to official Photon v1.4. "
            f"Expected SHA-1 {EXPECTED_SHA1}, got {actual_sha1}."
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as src:
        try:
            shader = src.read(TARGET).decode("utf-8")
        except KeyError as exc:
            raise ValueError(f"Required shader is missing: {TARGET}") from exc

        if NEW_BLOCK in shader:
            raise ValueError("The Whitecap patch is already applied.")
        if shader.count(OLD_BLOCK) != 1:
            raise ValueError("Photon v1.4 shader does not match the expected patch context.")

        patched_shader = shader.replace(OLD_BLOCK, NEW_BLOCK, 1)
        with zipfile.ZipFile(destination, "w") as dst:
            for info in src.infolist():
                data = patched_shader.encode("utf-8") if info.filename == TARGET else src.read(info.filename)
                dst.writestr(info, data)

    # Re-open and verify the resulting archive rather than trusting the write operation.
    with zipfile.ZipFile(destination, "r") as result:
        check = result.read(TARGET).decode("utf-8")
        if NEW_BLOCK not in check or OLD_BLOCK in check:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Post-write verification failed.")
        if len(result.namelist()) == 0:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Output archive is unexpectedly empty.")

    print(f"Patched Photon v1.4 written to: {destination}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Official, unmodified Photon v1.4 ZIP")
    parser.add_argument("output_zip", type=Path, help="Path for the patched ZIP")
    args = parser.parse_args()
    try:
        apply_patch(args.input_zip, args.output_zip)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
