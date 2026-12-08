#!/usr/bin/env python3
"""Build a complete Photon v1.4 ZIP with Whitecap water and Voxy compatibility."""

from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
import zipfile
from pathlib import Path

from tools.build_compatibility_fix import build as build_compatibility_v6
from tools.build_water_face_tbn_test import build as build_water_face_tbn_v9

EXPECTED_CHANGED_FILES = {
    "shaders/program/gbuffers_all_solid.fsh",
    "shaders/program/d4_deferred_shading.fsh",
    "shaders/include/buffers.glsl",
    "shaders/program/gbuffers_all_translucent.fsh",
    "shaders/program/gbuffers_all_translucent.vsh",
}
SHADOW_FILES = {
    "shaders/program/shadow.vsh",
    "shaders/program/shadow.fsh",
}


def assert_shadow_programs_unchanged(original: zipfile.ZipFile, result: zipfile.ZipFile) -> None:
    """The Voxy shadow-boundary mixin owns its fade; preserve Photon shadow passes verbatim."""
    for path in SHADOW_FILES:
        if original.read(path) != result.read(path):
            raise RuntimeError(f"Shadow program must remain identical to original Photon: {path}")


def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Original Photon archive not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output archives must be different.")

    with tempfile.TemporaryDirectory(prefix="photon-v1.4-ready-") as temp_dir:
        temp = Path(temp_dir)
        v6_zip = temp / "photon-whitecap-voxy-v6.zip"
        v9_zip = temp / "photon-whitecap-water-face-tbn-v9.zip"

        # Build Whitecap/Photon/Voxy render-target compatibility and the water
        # face-TBN correction. Do not patch the shadow programs: their original
        # Photon code is compatible with Voxy's own shadow-boundary injection.
        build_compatibility_v6(source, v6_zip)
        build_water_face_tbn_v9(v6_zip, v9_zip)

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(v9_zip.read_bytes())

    with zipfile.ZipFile(source, "r") as original, zipfile.ZipFile(destination, "r") as result:
        bad = result.testzip()
        if bad:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Final Photon ZIP CRC validation failed at {bad}.")

        changed = {
            name for name in original.namelist()
            if original.read(name) != result.read(name)
        }
        if changed != EXPECTED_CHANGED_FILES:
            destination.unlink(missing_ok=True)
            raise RuntimeError(
                "Unexpected final shader file set: "
                + ", ".join(sorted(changed))
            )

        assert_shadow_programs_unchanged(original, result)

        def read(path: str) -> str:
            return result.read(path).decode("utf-8")

        solid = read("shaders/program/gbuffers_all_solid.fsh")
        deferred = read("shaders/program/d4_deferred_shading.fsh")
        buffers = read("shaders/include/buffers.glsl")
        voxy_json = read("shaders/program/voxy.json")
        blend = read("shaders/program/c1_blend_layers.fsh")
        water_fsh = read("shaders/program/gbuffers_all_translucent.fsh")
        water_vsh = read("shaders/program/gbuffers_all_translucent.vsh")

        required = [
            ("No-LOD Whitecap albedo marker", "whitecap_ground_color = vec4(base_color.rgb, 1.0);", solid),
            ("No-LOD deferred Whitecap albedo read", "texelFetch(colortex15, texel, 0)", deferred),
            ("Voxy water G-buffer target", '"translucentDrawBuffers": [\n        13,\n        16\n    ]', voxy_json),
            ("Photon normal/specular buffer", "const int colortex2Format  = RGBA16;", buffers),
            ("Voxy water buffer", "const int colortex16Format = RGBA16;", buffers),
            ("Water face-TBN fix", "photon_face_tbn", water_fsh),
            ("Water smooth normal varying", "photon_water_normal = tbn[2]", water_vsh),
            ("Original Voxy colortex16 sampler", "uniform sampler2D colortex16; // distant water gbuffer 0", blend),
        ]
        for label, marker, body in required:
            if marker not in body:
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Final archive is missing {label}: {marker}")
        if "RENDERTARGETS: 16" in solid or "whitecap_ground_color = vec4(base_color.rgb, 0.0);" in solid:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The ordinary Photon solid pass must not write Whitecap markers into Voxy colortex16.")
        if "colortex16" in deferred or "vxDepthTexTrans" in deferred:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Deferred shading must not repurpose Voxy's colortex16 water G-buffer.")

    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    print(f"Complete Photon shader pack written: {destination}")
    print(f"Changed exactly {len(EXPECTED_CHANGED_FILES)} shader files.")
    print("Included: Whitecap water compatibility and stable water face-TBN.")
    print("Preserved: original Photon shadow.vsh/shadow.fsh; Voxy retains its native shadow-boundary handling.")
    print("Preserved: Voxy exclusively owns colortex16 for water; the Photon solid pass uses original targets 1/2.")
    print(f"SHA-256: {digest}")
    print("ZIP CRC, exact changed-file set, and original shadow-program checks passed.")
    print("In-game shadow appearance still requires visual verification.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_zip", type=Path, help="Clean Photon v1.4 ZIP (SHA-1 pinned)")
    parser.add_argument("output_zip", type=Path, help="Complete patched Photon v1.4 ZIP")
    args = parser.parse_args()
    try:
        build(args.original_zip, args.output_zip)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
