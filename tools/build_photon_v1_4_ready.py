#!/usr/bin/env python3
"""Build a complete Photon v1.4 ZIP with Whitecap water and stable Voxy shadows."""

from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
import zipfile
from pathlib import Path

from tools.build_compatibility_fix import build as build_compatibility_v6
from tools.build_water_face_tbn_test import build as build_water_face_tbn_v9
from tools.build_photon_voxy_stable_shadows import patch_archive as patch_voxy_shadows

EXPECTED_CHANGED_FILES = {
    "shaders/program/gbuffers_all_solid.fsh",
    "shaders/program/d4_deferred_shading.fsh",
    "shaders/include/buffers.glsl",
    "shaders/program/gbuffers_all_translucent.fsh",
    "shaders/program/gbuffers_all_translucent.vsh",
    "shaders/program/shadow.vsh",
    "shaders/program/shadow.fsh",
}

def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Original Photon archive not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output archives must be different.")

    with tempfile.TemporaryDirectory(prefix="photon-v1.4-ready-") as temp_dir:
        temp = Path(temp_dir)
        v6_zip = temp / "photon-whitecap-voxy-v6.zip"
        v9_zip = temp / "photon-whitecap-water-face-tbn-v9.zip"
        stable_shadow_zip = temp / "photon-whitecap-voxy-stable-shadows.zip"

        # Rebuild the known-good Whitecap/Photon/Voxy render-target layout,
        # apply the water face-TBN correction, then replace Voxy's screen-space
        # shadow dithering with a world-anchored version inside Photon itself.
        build_compatibility_v6(source, v6_zip)
        build_water_face_tbn_v9(v6_zip, v9_zip)
        patch_voxy_shadows(v9_zip, stable_shadow_zip)

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(stable_shadow_zip.read_bytes())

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

        def read(path: str) -> str:
            return result.read(path).decode("utf-8")

        solid = read("shaders/program/gbuffers_all_solid.fsh")
        deferred = read("shaders/program/d4_deferred_shading.fsh")
        buffers = read("shaders/include/buffers.glsl")
        voxy_json = read("shaders/program/voxy.json")
        blend = read("shaders/program/c1_blend_layers.fsh")
        water_fsh = read("shaders/program/gbuffers_all_translucent.fsh")
        water_vsh = read("shaders/program/gbuffers_all_translucent.vsh")
        shadow_vsh = read("shaders/program/shadow.vsh")
        shadow_fsh = read("shaders/program/shadow.fsh")

        required = [
            ("Whitecap albedo marker", "whitecap_ground_color = vec4(base_color.rgb, 0.0);", solid),
            ("Voxy translucent depth guard", "texelFetch(vxDepthTexTrans, texel, 0)", deferred),
            ("Voxy water G-buffer target", '"translucentDrawBuffers": [\n        13,\n        16\n    ]', voxy_json),
            ("Photon normal/specular buffer", "const int colortex2Format  = RGBA16;", buffers),
            ("Voxy water buffer", "const int colortex16Format = RGBA16;", buffers),
            ("Water face-TBN fix", "photon_face_tbn", water_fsh),
            ("Water smooth normal varying", "photon_water_normal = tbn[2]", water_vsh),
            ("Shadow world-position varying", "photon_voxy_shadow_world_pos = pos + cameraPosition", shadow_vsh),
            ("Shadow mixin skip marker", "photon_voxy_shadow_boundary_distance", shadow_fsh),
            ("World-anchored Bayer pattern", "floor(world_position.xz * 8.0)", shadow_fsh),
            ("Voxy shadow fade start", "voxyLodBoundaryFadeStart", shadow_fsh),
            ("Voxy shadow fade end", "voxyLodBoundaryFadeEnd", shadow_fsh),
            ("Original Voxy colortex16 sampler", "uniform sampler2D colortex16; // distant water gbuffer 0", blend),
        ]
        for label, marker, body in required:
            if marker not in body:
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Final archive is missing {label}: {marker}")

        fade_block = shadow_fsh.split("void main() {", 1)[1].split("#endif", 1)[0]
        if "gl_FragCoord" in fade_block:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The Voxy shadow fade still depends on screen-space coordinates.")

    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    print(f"Complete Photon shader pack written: {destination}")
    print(f"Changed exactly {len(EXPECTED_CHANGED_FILES)} shader files.")
    print("Included: Whitecap water compatibility, stable water face-TBN, world-anchored Voxy shadow fade.")
    print("Preserved: Voxy colortex16 water G-buffer and Photon colortex2 normal/specular buffer.")
    print(f"SHA-256: {digest}")
    print("ZIP CRC and structural checks passed; in-game shadow appearance still requires visual verification.")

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
