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

SSRT_FILE = "shaders/include/lighting/shadows/ssrt.glsl"
SSRT_DEPTH_OLD = """            lod_depth_tex,
            lod_projection_matrix,
            lod_projection_matrix_inverse,
            vec3(position_screen_xy, depth_lod),
            screen_to_view_space("""
SSRT_DEPTH_NEW = """            lod_depth_tex,
            lod_projection_matrix,
            lod_projection_matrix_inverse,
            vec3(position_screen_xy, depth),
            screen_to_view_space("""

EXPECTED_CHANGED_FILES = {
    "shaders/program/gbuffers_all_solid.fsh",
    "shaders/program/d4_deferred_shading.fsh",
    "shaders/include/buffers.glsl",
    "shaders/program/gbuffers_all_translucent.fsh",
    "shaders/program/gbuffers_all_translucent.vsh",
    SSRT_FILE,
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

def patch_voxy_lod_ssrt(source_zip: Path, destination_zip: Path) -> None:
    """Apply the reported Voxy LOD SSRT depth-coordinate workaround from Photon PR #462."""
    with zipfile.ZipFile(source_zip, "r") as src:
        infos = src.infolist()
        try:
            ssrt = src.read(SSRT_FILE).decode("utf-8")
        except KeyError as exc:
            raise ValueError(f"Photon SSRT include is missing: {SSRT_FILE}") from exc
        count = ssrt.count(SSRT_DEPTH_OLD)
        if count != 1:
            raise ValueError(f"Expected one Voxy LOD SSRT origin anchor; found {count}.")
        patched = ssrt.replace(SSRT_DEPTH_OLD, SSRT_DEPTH_NEW, 1)
        destination_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info in infos:
                data = b"" if info.is_dir() else src.read(info.filename)
                if info.filename == SSRT_FILE:
                    data = patched.encode("utf-8")
                dst.writestr(info, data)



def build(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Original Photon archive not found: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output archives must be different.")

    with tempfile.TemporaryDirectory(prefix="photon-v1.4-ready-") as temp_dir:
        temp = Path(temp_dir)
        v6_zip = temp / "photon-whitecap-voxy-v6.zip"
        v9_zip = temp / "photon-whitecap-water-face-tbn-v9.zip"
        v10_zip = temp / "photon-whitecap-voxy-ssrt-diagnostic-v10.zip"

        # Build Whitecap/Photon/Voxy render-target compatibility and the water
        # face-TBN correction, then the targeted Voxy LOD SSRT workaround from
        # Photon PR #462. The regular shadow map programs remain byte-identical.
        build_compatibility_v6(source, v6_zip)
        build_water_face_tbn_v9(v6_zip, v9_zip)
        patch_voxy_lod_ssrt(v9_zip, v10_zip)

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(v10_zip.read_bytes())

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
        ssrt = read(SSRT_FILE)

        required = [
            ("No-LOD Whitecap albedo marker", "whitecap_ground_color = vec4(base_color.rgb, 1.0);", solid),
            ("No-LOD deferred Whitecap albedo read", "texelFetch(colortex15, texel, 0)", deferred),
            ("Voxy water G-buffer target", '"translucentDrawBuffers": [\n        13,\n        16\n    ]', voxy_json),
            ("Photon normal/specular buffer", "const int colortex2Format  = RGBA16;", buffers),
            ("Voxy water buffer", "const int colortex16Format = RGBA16;", buffers),
            ("Water face-TBN fix", "photon_face_tbn", water_fsh),
            ("Water smooth normal varying", "photon_water_normal = tbn[2]", water_vsh),
            ("Original Voxy colortex16 sampler", "uniform sampler2D colortex16; // distant water gbuffer 0", blend),
            ("Voxy Whitecap terrain marker", "whitecap_ground_color = vec4(base_color.rgb, 0.0);", solid),
            ("Voxy Whitecap deferred read", "texelFetch(colortex16, texel, 0)", deferred),
            ("Voxy translucent-depth guard", "vxDepthTexTrans", deferred),
            ("SSRT Voxy LOD depth workaround", "vec3(position_screen_xy, depth),", ssrt),
        ]
        for label, marker, body in required:
            if marker not in body:
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"Final archive is missing {label}: {marker}")
        voxy_solid = solid.split("#else", 1)[0]
        if "RENDERTARGETS: 16,1" not in voxy_solid:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The Voxy solid pass is missing the Whitecap terrain albedo output.")
        if "whitecap_ground_color = vec4(base_color.rgb, 0.0);" not in voxy_solid:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The Voxy Whitecap terrain marker must retain alpha=0.")
        if "max_of(whitecap_ground.rgb) > eps" not in deferred or "voxy_translucent_depth >= 1.0" not in deferred:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Voxy water-depth guards for the shared colortex16 buffer are incomplete.")
        if ssrt.count(SSRT_DEPTH_NEW) != 1:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The Voxy LOD SSRT workaround was not applied exactly once.")
        if ssrt.count("screen_to_view_space(\n                lod_projection_matrix_inverse,\n                vec3(position_screen_xy, depth_lod),") != 1:
            destination.unlink(missing_ok=True)
            raise RuntimeError("The LOD-space ray origin reconstruction was unexpectedly changed.")

    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    print(f"Complete Photon shader pack written: {destination}")
    print(f"Changed exactly {len(EXPECTED_CHANGED_FILES)} shader files.")
    print("Included: Whitecap wet-sand terrain marker, water output mapping, and stable water face-TBN.")
    print("SSRT: applied the Voxy LOD depth-coordinate workaround from Photon PR #462; SSRT on Voxy LODs may be reduced.")
    print("Preserved: original Photon shadow.vsh/shadow.fsh and Voxy's native colortex16 water target.")
    print(f"SHA-256: {digest}")
    print("ZIP CRC, exact changed-file set, SSRT markers, and original shadow-program checks passed.")
    print("Cloud-shadow and full in-game appearance still require visual verification.")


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
