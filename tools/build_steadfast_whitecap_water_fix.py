#!/usr/bin/env python3
"""Patch the official Steadfast 0.9.0 shader ZIP for smooth Whitecap water shading.

The patch keeps Whitecap's geometric displacement and vertex-normal tilt.
It separates Steadfast's flat per-face normal (used as the water-face basis)
from a smoothly interpolated copy of the Whitecap vertex normal.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

UPSTREAM_REPOSITORY = "coderbot16/Steadfast"
UPSTREAM_COMMIT = "707bc7a1596ffe55edd8c72e0fadad62091247cf"

LIT_VSH = "shaders/program/world/lit.vsh"
LIT_FSH = "shaders/program/world/lit.fsh"
TRANSLUCENT_SLANG = "shaders/environment/lighting/translucent.slang"
LIT_VOXY_FSH = "shaders/program/world/lit_voxy.fsh"

# Exact source-file blob hashes at the Steadfast 0.9.0 release commit.
# Upstream build.sh copies src/ into shaders/ without rewriting file contents.
EXPECTED_SHA1 = {
    LIT_VSH: "1cc30aa2a7261277b3d584fa5aeb98eadaa85e5e",
    LIT_FSH: "18e6a36e424466eb59fd0a757d57e3e567de2e40",
    TRANSLUCENT_SLANG: "661b979db42f10bcb0b94caed1a31873c68b4fd9",
    LIT_VOXY_FSH: "7c4b1a6e1830db3475b259a276861544fc9ef9ef",
}

VARYING_OUT_ANCHOR = "flat out uint perFace;\n"
VARYING_OUT_INSERT = """flat out uint perFace;
#if defined(TRANSLUCENT)
    // Whitecap's vertex-normal tilt must be interpolated across the water mesh.
    // Keep this separate from perFace, which is intentionally flat-qualified.
    out float3 whitecapWaterNormal;
#endif
"""

WORLD_NORMAL_ANCHOR = """\tfloat3 worldNormal = FetchWorldNormal();
\tfloat3 worldTangent = FetchWorldTangent();
\tbool handedness = FetchTangentHandedness();
\tuint materialID = FetchMaterialID(worldNormal, currentRenderedItemId);
"""
WORLD_NORMAL_INSERT = """\tfloat3 worldNormal = FetchWorldNormal();
\tfloat3 worldTangent = FetchWorldTangent();
\tbool handedness = FetchTangentHandedness();
\tuint materialID = FetchMaterialID(worldNormal, currentRenderedItemId);

\t#if defined(TRANSLUCENT)
\t\t// Default smooth copy; the fragment shader uses it for water only.
\t\twhitecapWaterNormal = worldNormal;
\t#endif
"""

PER_FACE_ANCHOR = "\tperFace = EncodePerFace(worldNormal, worldTangent, handedness, materialID);\n"
PER_FACE_INSERT = """\tfloat3 faceNormal = worldNormal;
\tfloat3 faceTangent = worldTangent;

\t#if defined(TRANSLUCENT) && defined(HAS_BLOCK_ATTRIBUTES)
\t\t// Whitecap tilts the top-water vertex normal. Steadfast packs perFace as
\t\t// flat data, so encoding that tilted normal makes each triangle use one
\t\t// different wave normal. Keep a stable geometric frame in the flat pack.
\t\t// at_midBlock.y < -23 is Steadfast's existing top-water-face test.
\t\tif (materialID == WATER && at_midBlock.y < -23.0 && worldNormal.y > 0.0) {
\t\t\tfaceNormal = float3(0.0, 1.0, 0.0);

\t\t\t// Also keep the optional encoded TBN tangent aligned to the block grid.
\t\t\tfloat2 tangentXZ = worldTangent.xz;
\t\t\tif (dot(tangentXZ, tangentXZ) < 1e-4) {
\t\t\t\ttangentXZ = float2(1.0, 0.0);
\t\t\t}
\t\t\tif (abs(tangentXZ.x) >= abs(tangentXZ.y)) {
\t\t\t\tfaceTangent = float3(tangentXZ.x >= 0.0 ? 1.0 : -1.0, 0.0, 0.0);
\t\t\t} else {
\t\t\t\tfaceTangent = float3(0.0, 0.0, tangentXZ.y >= 0.0 ? 1.0 : -1.0);
\t\t\t}
\t\t}
\t#endif

\tperFace = EncodePerFace(faceNormal, faceTangent, handedness, materialID);
"""

VARYING_IN_ANCHOR = "flat in uint perFace;\n"
VARYING_IN_INSERT = """flat in uint perFace;
#if defined(TRANSLUCENT)
    in float3 whitecapWaterNormal;
#endif
"""

TRANSLUCENT_CALL_ANCHOR = """\t\t\tfragmentColor,
\t\t\tworldNormal,
\t\t\tcameraRelativePos,
"""
TRANSLUCENT_CALL_INSERT = """\t\t\tfragmentColor,
\t\t\tworldNormal,
\t\t\twhitecapWaterNormal,
\t\t\tcameraRelativePos,
"""

VOXY_TRANSLUCENT_CALL_ANCHOR = "\\t\\t\\tworldNormal,\\n\\t\\t\\tcameraRelativePos,\\n"
VOXY_TRANSLUCENT_CALL_INSERT = "\\t\\t\\tworldNormal,\\n\\t\\t\\tworldNormal,\\n\\t\\t\\tcameraRelativePos,\\n"

PARALLAX_SIGNATURE_ANCHOR = """\tfloat3 worldNormal,
\tfloat3 worldTangent,
\tfloat3 worldBinormal
) {
\tfloat3x3 worldTBN = float3x3(worldTangent, worldBinormal, worldNormal);
"""
PARALLAX_SIGNATURE_INSERT = """\tfloat3 worldFaceNormal,
\tfloat3 waveNormal,
\tfloat3 worldTangent,
\tfloat3 worldBinormal
) {
\t// Use the smooth Whitecap normal for the wave basis, but retain the
\t// stable face normal for top/side classification and parallax eligibility.
\tfloat3x3 worldTBN = float3x3(worldTangent, worldBinormal, waveNormal);
"""

PARALLAX_FACE_TEST_OLD = "abs(float(worldNormal.y > 0.9999))"
PARALLAX_FACE_TEST_NEW = "abs(float(worldFaceNormal.y > 0.9999))"
PARALLAX_FACING_OLD = "float facing = worldNormal.y >= 0.0 ? 1.0 : -1.0;"
PARALLAX_FACING_NEW = "float facing = worldFaceNormal.y >= 0.0 ? 1.0 : -1.0;"

TRANSLUCENT_SIGNATURE_ANCHOR = """\tfloat4 fragmentColor,
\tfloat3 worldNormal,
\tfloat3 cameraRelativePos,
"""
TRANSLUCENT_SIGNATURE_INSERT = """\tfloat4 fragmentColor,
\tfloat3 worldNormal,
\tfloat3 whitecapWaterNormal,
\tfloat3 cameraRelativePos,
"""

WAVE_NORMAL_ANCHOR = """\tfloat srcAlpha = 1.0 - fragmentColor.a;
\tfragmentColor.rgb *= fragmentColor.a;
\tfloat3 normal = worldNormal;
"""
WAVE_NORMAL_INSERT = """\tfloat srcAlpha = 1.0 - fragmentColor.a;
\tfragmentColor.rgb *= fragmentColor.a;
\tfloat3 normal = worldNormal;

\t// Steadfast's perFace normal remains the stable block-face normal. Use
\t// Whitecap's smoothly interpolated normal as the local wave-frame normal.
\tfloat3 waveNormal = worldNormal;
\tif (materialID == WATER && worldNormal.y > 0.9999) {
\t\twaveNormal = normalize(whitecapWaterNormal);
\t\tif (dot(waveNormal, worldNormal) < 0.0) {
\t\t\twaveNormal = -waveNormal;
\t\t}
\t}
"""

WATER_TBN_OLD = "WaterTBN(worldNormal, worldTangent, worldBinormal);"
WATER_TBN_NEW = "WaterTBN(waveNormal, worldTangent, worldBinormal);"

# The two call sites have different indentation depths in Steadfast 0.9.0.
PARALLAX_CALL_OLD_1 = (
    "\t\t\t\tworldNormal,\n"
    "\t\t\t\tworldTangent,\n"
    "\t\t\t\tworldBinormal);"
)
PARALLAX_CALL_NEW_1 = (
    "\t\t\t\tworldNormal,\n"
    "\t\t\t\twaveNormal,\n"
    "\t\t\t\tworldTangent,\n"
    "\t\t\t\tworldBinormal);"
)
PARALLAX_CALL_OLD_2 = (
    "\t\t\t\t\tworldNormal,\n"
    "\t\t\t\t\tworldTangent,\n"
    "\t\t\t\t\tworldBinormal);"
)
PARALLAX_CALL_NEW_2 = (
    "\t\t\t\t\tworldNormal,\n"
    "\t\t\t\t\twaveNormal,\n"
    "\t\t\t\t\tworldTangent,\n"
    "\t\t\t\t\tworldBinormal);"
)


def git_blob_sha1(data: bytes) -> str:
    """Return Git's blob object ID for a file's exact bytes."""
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected exactly one insertion anchor, found {count}.")
    return source.replace(old, new, 1)


def patch_lit_vsh(source: str) -> str:
    source = replace_once(source, VARYING_OUT_ANCHOR, VARYING_OUT_INSERT, "lit.vsh varying output")
    source = replace_once(source, WORLD_NORMAL_ANCHOR, WORLD_NORMAL_INSERT, "lit.vsh world normal")
    source = replace_once(source, PER_FACE_ANCHOR, PER_FACE_INSERT, "lit.vsh per-face encoding")
    return source


def patch_lit_fsh(source: str) -> str:
    source = replace_once(source, VARYING_IN_ANCHOR, VARYING_IN_INSERT, "lit.fsh varying input")
    source = replace_once(source, TRANSLUCENT_CALL_ANCHOR, TRANSLUCENT_CALL_INSERT, "lit.fsh translucent call")
    return source


def patch_lit_voxy_fsh(source: str) -> str:
    # Voxy exposes a flat geometry normal, not the smooth Whitecap vertex varying.
    # Pass it in the new parameter slot so the TranslucentLighting signature remains aligned.
    return replace_once(
        source,
        VOXY_TRANSLUCENT_CALL_ANCHOR,
        VOXY_TRANSLUCENT_CALL_INSERT,
        "lit_voxy.fsh translucent call",
    )


def patch_translucent_slang(source: str) -> str:
    source = replace_once(source, PARALLAX_SIGNATURE_ANCHOR, PARALLAX_SIGNATURE_INSERT,
                          "translucent parallax signature")
    source = replace_once(source, PARALLAX_FACE_TEST_OLD, PARALLAX_FACE_TEST_NEW,
                          "translucent parallax face test")
    source = replace_once(source, PARALLAX_FACING_OLD, PARALLAX_FACING_NEW,
                          "translucent parallax facing")
    source = replace_once(source, TRANSLUCENT_SIGNATURE_ANCHOR, TRANSLUCENT_SIGNATURE_INSERT,
                          "translucent lighting signature")
    source = replace_once(source, WAVE_NORMAL_ANCHOR, WAVE_NORMAL_INSERT,
                          "translucent smooth wave normal")
    source = replace_once(source, WATER_TBN_OLD, WATER_TBN_NEW,
                          "translucent water TBN")
    source = replace_once(source, PARALLAX_CALL_OLD_1, PARALLAX_CALL_NEW_1,
                          "translucent parallax call (screenspace refraction)")
    source = replace_once(source, PARALLAX_CALL_OLD_2, PARALLAX_CALL_NEW_2,
                          "translucent parallax call (reflection fallback)")
    return source


def patch_sources(files: dict[str, bytes]) -> dict[str, bytes]:
    missing = [path for path in EXPECTED_SHA1 if path not in files]
    if missing:
        raise ValueError(f"Steadfast 0.9.0 archive is missing required files: {missing}")

    for path, expected in EXPECTED_SHA1.items():
        actual = git_blob_sha1(files[path])
        if actual != expected:
            raise ValueError(
                f"{path} does not match the official Steadfast 0.9.0 source (Git blob SHA-1). "
                f"Expected SHA-1 {expected}, got {actual}."
            )

    patched = dict(files)
    patched[LIT_VSH] = patch_lit_vsh(files[LIT_VSH].decode("utf-8")).encode("utf-8")
    patched[LIT_FSH] = patch_lit_fsh(files[LIT_FSH].decode("utf-8")).encode("utf-8")
    patched[TRANSLUCENT_SLANG] = patch_translucent_slang(
        files[TRANSLUCENT_SLANG].decode("utf-8")
    ).encode("utf-8")
    patched[LIT_VOXY_FSH] = patch_lit_voxy_fsh(
        files[LIT_VOXY_FSH].decode("utf-8")
    ).encode("utf-8")
    return patched


def build(source_zip: Path, destination_zip: Path) -> None:
    if not source_zip.is_file():
        raise FileNotFoundError(f"Steadfast 0.9.0 ZIP not found: {source_zip}")
    if source_zip.resolve() == destination_zip.resolve():
        raise ValueError("Input and output ZIP paths must differ.")

    with zipfile.ZipFile(source_zip, "r") as src:
        bad = src.testzip()
        if bad:
            raise zipfile.BadZipFile(f"Input ZIP CRC validation failed at {bad}.")
        file_data = {
            path: src.read(path)
            for path in EXPECTED_SHA1
            if path in src.namelist()
        }
        patched = patch_sources(file_data)

        destination_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            destination_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as dst:
            for info in src.infolist():
                data = b"" if info.is_dir() else src.read(info.filename)
                if info.filename in patched:
                    data = patched[info.filename]
                dst.writestr(info, data)

    with zipfile.ZipFile(destination_zip, "r") as result, zipfile.ZipFile(source_zip, "r") as original:
        bad = result.testzip()
        if bad:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError(f"Output ZIP CRC validation failed at {bad}.")
        changed = [
            path for path in original.namelist()
            if not info_is_dir(path) and original.read(path) != result.read(path)
        ]
        if set(changed) != set(EXPECTED_SHA1) or len(changed) != 4:
            destination_zip.unlink(missing_ok=True)
            raise RuntimeError(
                "Expected only the four Steadfast lighting and Voxy files to change; "
                f"changed entries: {changed}"
            )
        verify_output(result)

    print(f"Output written: {destination_zip}")
    print("Changed only:")
    for path in EXPECTED_SHA1:
        print(f"  - {path}")
    print("Preserved: Whitecap geometric displacement, Whitecap shaderPackShading, Steadfast's procedural water waves, refraction, reflections, and water absorption.")
    print("ZIP CRC and four-file-only checks passed. In-game rendering still needs verification.")


def info_is_dir(path: str) -> bool:
    return path.endswith("/")


def verify_output(archive: zipfile.ZipFile) -> None:
    vsh = archive.read(LIT_VSH).decode("utf-8")
    fsh = archive.read(LIT_FSH).decode("utf-8")
    translucent = archive.read(TRANSLUCENT_SLANG).decode("utf-8")
    voxy = archive.read(LIT_VOXY_FSH).decode("utf-8")

    required = (
        "out float3 whitecapWaterNormal;",
        "whitecapWaterNormal = worldNormal;",
        "faceNormal = float3(0.0, 1.0, 0.0);",
        "at_midBlock.y < -23.0",
    )
    for marker in required:
        if marker not in vsh:
            raise RuntimeError(f"Missing vertex-shader patch marker: {marker}")
    if "in float3 whitecapWaterNormal;" not in fsh:
        raise RuntimeError("The smooth water-normal input is missing from lit.fsh.")
    if "whitecapWaterNormal," not in fsh:
        raise RuntimeError("The smooth water normal is not passed into TranslucentLighting.")
    if "float3 whitecapWaterNormal," not in translucent:
        raise RuntimeError("TranslucentLighting does not receive the smooth water normal.")
    if "WaterTBN(waveNormal, worldTangent, worldBinormal);" not in translucent:
        raise RuntimeError("The water TBN is not built from the smooth interpolated normal.")
    if "worldFaceNormal.y > 0.9999" not in translucent:
        raise RuntimeError("Parallax face classification no longer uses the stable face normal.")
    if "worldNormal.y > 0.9999" not in translucent:
        raise RuntimeError("Reflection fallback no longer retains the stable face normal.")
    voxy_call = (
        "\\t\\t\\tworldNormal,\\n"
        "\\t\\t\\tworldNormal,\\n"
        "\\t\\t\\tcameraRelativePos,"
    )
    if voxy_call not in voxy:
        raise RuntimeError("Voxy's TranslucentLighting call does not provide the new normal argument.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip", type=Path, help="Official Steadfast-0.9.0.zip")
    parser.add_argument(
        "output_zip",
        nargs="?",
        type=Path,
        default=Path("Steadfast-0.9.0-patch.zip"),
        help="Output ZIP (default: Steadfast-0.9.0-patch.zip)",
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
