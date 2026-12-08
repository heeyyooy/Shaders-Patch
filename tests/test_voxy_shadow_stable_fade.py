import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_photon_voxy_stable_shadows import (
    FRAGMENT_INPUTS_AND_FUNCTIONS,
    FRAGMENT_MAIN,
    FRAGMENT_INPUT_ANCHOR,
    VERTEX_DECL,
    VERTEX_DECL_ANCHOR,
    VERTEX_POSITION,
    VERTEX_POSITION_ANCHOR,
    patch_archive,
)


class VoxyShadowStableFadeTests(unittest.TestCase):
    def test_vertex_exports_absolute_world_position(self):
        self.assertIn("out vec3 photon_voxy_shadow_world_pos", VERTEX_DECL)
        self.assertIn("photon_voxy_shadow_world_pos = pos + cameraPosition", VERTEX_POSITION)

    def test_fade_uses_voxy_boundary_uniforms(self):
        self.assertIn("voxyLodBoundaryFadeStart", FRAGMENT_INPUTS_AND_FUNCTIONS)
        self.assertIn("voxyLodBoundaryFadeEnd", FRAGMENT_INPUTS_AND_FUNCTIONS)
        self.assertIn("smoothstep(", FRAGMENT_MAIN)

    def test_voxy_mixin_marker_is_present_and_dither_is_world_anchored(self):
        self.assertIn("photon_voxy_shadow_boundary_distance", FRAGMENT_INPUTS_AND_FUNCTIONS)
        self.assertIn("floor(world_position.xz * 8.0)", FRAGMENT_INPUTS_AND_FUNCTIONS)
        self.assertNotIn("gl_FragCoord", FRAGMENT_MAIN)

    def test_custom_fade_is_scoped_to_voxy(self):
        self.assertIn("#ifdef VOXY", FRAGMENT_INPUTS_AND_FUNCTIONS)
        self.assertIn("#if defined VOXY && !defined PROGRAM_SHADOW_ENTITIES", FRAGMENT_MAIN)

    def test_patch_modifies_only_the_two_shared_shadow_programs(self):
        vertex = (
            VERTEX_DECL_ANCHOR
            + "\nvoid main() {\n"
            + VERTEX_POSITION_ANCHOR
            + "\n}\n"
        )
        fragment = FRAGMENT_INPUT_ANCHOR + "\nvoid main() {\n}\n"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.zip"
            output = root / "fixed.zip"
            with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("shaders/program/shadow.vsh", vertex)
                archive.writestr("shaders/program/shadow.fsh", fragment)
                archive.writestr("shaders/other.txt", "untouched")
            patch_archive(source, output)
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(output) as fixed:
                self.assertIsNone(fixed.testzip())
                changed = [
                    name
                    for name in original.namelist()
                    if original.read(name) != fixed.read(name)
                ]
                self.assertEqual(
                    changed,
                    [
                        "shaders/program/shadow.vsh",
                        "shaders/program/shadow.fsh",
                    ],
                )
                self.assertEqual(fixed.read("shaders/other.txt"), b"untouched")
                self.assertIn(
                    b"photon_voxy_shadow_world_pos",
                    fixed.read("shaders/program/shadow.vsh"),
                )
                self.assertIn(
                    b"photon_voxy_shadow_boundary_distance",
                    fixed.read("shaders/program/shadow.fsh"),
                )


if __name__ == "__main__":
    unittest.main()
