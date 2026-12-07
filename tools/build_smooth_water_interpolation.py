#!/usr/bin/env python3
"""Patch the Steadfast 0.9.0 shaderpack for smoothly interpolated Whitecap water normals.

The patch keeps the flat per-face material encoding, but adds a separate smooth
varying used only by the regular Iris water and Distant Horizons water programs.
The original pack ZIP is never modified in place.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

SOURCE_REPOSITORY = "coderbot16/Steadfast"
SOURCE_REVISION = "491bbf2da392867260a8af8f1dd90505886264df"

LIT_VERTEX = "shaders/program/world/lit.vsh"
LIT_FRAGMENT = "shaders/program/world/lit.fsh"

WATER_VERTEX_ENTRYPOINTS = (
    "shaders/gbuffers_water.vsh",
    "shaders/dh_water.vsh",
)
WATER_FRAGMENT_ENTRYPOINTS = (
    "shaders/gbuffers_water.fsh",
    "shaders/dh_water.fsh",
)
PATCHED_FILES = (
    LIT_VERTEX,
    LIT_FRAGMENT,
    *WATER_VERTEX_ENTRYPOINTS,
    *WATER_FRAGMENT_ENTRYPOINTS,
)

VERTEX_FACE_ANCHOR = "flat out uint perFace;\n"
VERTEX_NORMAL_ANCHOR = "\tfloat3 worldNormal = FetchWorldNormal();\n"
FRAGMENT_FACE_ANCHOR = "flat in uint perFace;\n"
FRAGMENT_NORMAL_ANCHOR = "\tfloat3 worldNormal = DecodePerFaceWorldNormal(perFace);\n"

VERTEX_VARYING = """#if defined(SMOOTH_WATER_NORMAL)
\t// Water needs a smoothly interpolated normal for Whitecap's per-vertex waves.
\tout float3 smoothWaterNormal;
#endif
"""
FRAGMENT_VARYING = """#if defined(SMOOTH_WATER_NORMAL)
\t// Smooth water normal, kept separate from the packed flat per-face data.
\tin float3 smoothWaterNormal;
#endif
"""
VERTEX_ASSIGNMENT = """#if defined(SMOOTH_WATER_NORMAL)
\tsmoothWaterNormal = worldNormal;
#endif
"""
FRAGMENT_OVERRIDE = """#if defined(SMOOTH_WATER_NORMAL)
\tif (materialID == WATER) {
\t\tworldNormal = normalize(smoothWaterNormal);
\t}
#endif
"""
VERTEX_INCLUDE = '#include "program/world/lit.vsh"'
FRAGMENT_INCLUDE = '#include "program/world/lit.fsh"'
MACRO_LINE = "#define SMOOTH_WATER_NORMAL\n"


def replace_once(source: str, anchor: str, replacement: str, label: str) -> str:
    count = source.count(anchor)
    if count != 1:
        raise ValueError(f"{label}: expected exactly one insertion anchor, found {count}.")
    return source.replace(anchor, replacement, 1)


def patch_lit_vertex(source: str) -> str:
    if "smoothWaterNormal" in source:
        raise ValueError("lit.vsh already contains the smooth water normal patch.")
    if "perFace = EncodePerFace(worldNormal, worldTangent, handedness, materialID);" not in source:
        raise ValueError("lit.vsh does not match the expected per-face encoding path.")

    source = replace_once(
        source,
        VERTEX_FACE_ANCHOR,
        VERTEX_FACE_ANCHOR + VERTEX_VARYING,
        "lit.vsh varying declaration",
    )
    return replace_once(
        source,
        VERTEX_NORMAL_ANCHOR,
        VERTEX_NORMAL_ANCHOR + VERTEX_ASSIGNMENT,
        "lit.vsh normal export",
    )


def patch_lit_fragment(source: str) -> str:
    if "smoothWaterNormal" in source:
        raise ValueError("lit.fsh already contains the smooth water normal patch.")
    if "DecodePerFaceMaterialID(perFace)" not in source or "DecodePerFaceWorldNormal(perFace)" not in source:
        raise ValueError("lit.fsh does not match the expected per-face decode path.")

    source = replace_once(
        source,
        FRAGMENT_FACE_ANCHOR,
        FRAGMENT_FACE_ANCHOR + FRAGMENT_VARYING,
        "lit.fsh varying declaration",
    )
    return replace_once(
        source,
        FRAGMENT_NORMAL_ANCHOR,
        FRAGMENT_NORMAL_ANCHOR + FRAGMENT_OVERRIDE,
        "lit.fsh water normal selection",
    )


def patch_water_entrypoint(source: str, include: str, label: str) -> str:
    if "SMOOTH_WATER_NORMAL" in source:
        raise ValueError(f"{label} already defines SMOOTH_WATER_NORMAL.")
    return replace_once(
        source,
        include,
        MACRO_LINE + include,
        f"{label} include",
    )


def patch_members(members: dict[str, bytes]) -> dict[str, bytes]:
    missing = [name for name in PATCHED_FILES if name not in members]
    if missing:
        raise ValueError("Input is missing required shader files: " + ", ".join(missing))

    try:
        lit_vertex = members[LIT_VERTEX].decode("utf-8")
        lit_fragment = members[LIT_FRAGMENT].decode("utf-8")
        water_vertex = {
            name: members[name].decode("utf-8") for name in WATER_VERTEX_ENTRYPOINTS
        }
        water_fragment = {
            name: members[name].decode("utf-8") for name in WATER_FRAGMENT_ENTRYPOINTS
        }
    except UnicodeDecodeError as exc:
        raise ValueError("A required shader file is not valid UTF-8.") from exc

    patched = dict(members)
    patched[LIT_VERTEX] = patch_lit_vertex(lit_vertex).encode("utf-8")
    patched[LIT_FRAGMENT] = patch_lit_fragment(lit_fragment).encode("utf-8")

    for name, content in water_vertex.items():
        patched[name] = patch_water_entrypoint(
            content, VERTEX_INCLUDE, name
        ).encode("utf-8")

    for name, content in water_fragment.items():
        patched[name] = patch_water_entrypoint(
            content, FRAGMENT_INCLUDE, name
        ).encode("utf-8")

    changed = [name for name in PATCHED_FILES if patched[name] != members[name]]
    if set(changed) != set(PATCHED_FILES):
        raise RuntimeError(
            "Unexpected patch scope. Expected all six water shader files to change; "
            f"changed: {changed}"
        )
    return patched


def build(source_zip: Path, destination_zip: Path) -> None:
    if not source_zip.is_file():
        raise FileNotFoundError(f"Input shader ZIP not found: {source_zip}")
    if source_zip.resolve() == destination_zip.resolve():
        raise ValueError("Input and output ZIP paths must differ.")
    if destination_zip.exists():
        raise FileExistsError(
            f"Output already exists: {destination_zip}. Choose another name; "
            "the original output will not be overwritten."
        )

    with zipfile.ZipFile(source_zip, "r") as src:
        bad = src.testzip()
        if bad:
            raise zipfile.BadZipFile(f"Input ZIP CRC validation failed at {bad}.")
        members = {
            info.filename: (b"" if info.is_dir() else src.read(info.filename))
            for info in src.infolist()
        }
        patched = patch_members(members)

        vertex = patched[LIT_VERTEX].decode("utf-8")
        fragment = patched[LIT_FRAGMENT].decode("utf-8")
        if "smoothWaterNormal = worldNormal;" not in vertex:
            raise RuntimeError("The smooth water normal is not exported from lit.vsh.")
        if "worldNormal = normalize(smoothWaterNormal);" not in fragment:
            raise RuntimeError("The smooth water normal is not consumed in lit.fsh.")
        if "perFace = EncodePerFace(worldNormal, worldTangent, handedness, materialID);" not in vertex:
            raise RuntimeError("The original perFace encoder was unexpectedly modified.")
        if "DecodePerFaceMaterialID(perFace)" not in fragment:
            raise RuntimeError("The original perFace material ID decoder was unexpectedly modified.")

        destination_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            destination_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as dst:
            for info in src.infolist():
                dst.writestr(info, patched[info.filename])

    try:
        with zipfile.ZipFile(destination_zip, "r") as result, zipfile.ZipFile(source_zip, "r") as original:
            bad = result.testzip()
            if bad:
                raise RuntimeError(f"Output ZIP CRC validation failed at {bad}.")
            changed = [
                name for name in original.namelist()
                if original.read(name) != result.read(name)
            ]
            if set(changed) != set(PATCHED_FILES) or len(changed) != len(PATCHED_FILES):
                raise RuntimeError(
                    "Output contains unexpected file changes. "
                    f"Expected: {sorted(PATCHED_FILES)}; actual: {changed}"
                )
            for name in PATCHED_FILES:
                text = result.read(name).decode("utf-8")
                if name in WATER_VERTEX_ENTRYPOINTS + WATER_FRAGMENT_ENTRYPOINTS:
                    if text.count(MACRO_LINE) != 1:
                        raise RuntimeError(f"{name}: water normal macro was not inserted exactly once.")
                elif name == LIT_VERTEX:
                    if text.count("out float3 smoothWaterNormal;") != 1:
                        raise RuntimeError("lit.vsh varying declaration is missing or duplicated.")
                elif name == LIT_FRAGMENT:
                    if text.count("in float3 smoothWaterNormal;") != 1:
                        raise RuntimeError("lit.fsh varying declaration is missing or duplicated.")
    except Exception:
        destination_zip.unlink(missing_ok=True)
        raise

    print(f"Output written: {destination_zip}")
    print("Changed only the shared lit shaders and the regular/DH water entrypoints.")
    print("Preserved: flat perFace material encoding, all other material paths, water animation and water surface shading.")
    print("ZIP CRC and six-file-only checks passed.")
    print("Voxy's separate lit_voxy.fsh path is not changed by this patch.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Original Steadfast 0.9.0 ZIP")
    parser.add_argument(
        "output_zip",
        type=Path,
        help="Output name: Smooth-Water-edit-of-coderbot-Steadfast.zip",
    )
    args = parser.parse_args()
    try:
        build(args.input_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
