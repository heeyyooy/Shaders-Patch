import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_photon_v1_4_ready import (
    EXPECTED_CHANGED_FILES,
    SHADOW_FILES,
    SSRT_FILE,
    SSRT_DEPTH_OLD,
    SSRT_DEPTH_NEW,
    assert_shadow_programs_unchanged,
)


class VoxyShadowBoundaryRegressionTests(unittest.TestCase):
    def test_shadow_programs_are_not_part_of_the_compatibility_patch(self):
        self.assertTrue(SHADOW_FILES.isdisjoint(EXPECTED_CHANGED_FILES))

    def test_only_the_voxy_lod_ssrt_ray_origin_is_changed(self):
        self.assertIn(SSRT_FILE, EXPECTED_CHANGED_FILES)
        self.assertIn("vec3(position_screen_xy, depth_lod)", SSRT_DEPTH_OLD)
        self.assertIn("vec3(position_screen_xy, depth)", SSRT_DEPTH_NEW)
        self.assertEqual(SSRT_FILES if False else SSRT_FILE,
                         "shaders/include/lighting/shadows/ssrt.glsl")

    def test_original_shadow_programs_must_remain_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original_path = root / "original.zip"
            candidate_path = root / "candidate.zip"
            with zipfile.ZipFile(original_path, "w") as archive:
                archive.writestr("shaders/program/shadow.vsh", "original vertex shadow pass")
                archive.writestr("shaders/program/shadow.fsh", "original fragment shadow pass")
            with zipfile.ZipFile(candidate_path, "w") as archive:
                archive.writestr("shaders/program/shadow.vsh", "original vertex shadow pass")
                archive.writestr("shaders/program/shadow.fsh", "original fragment shadow pass")
            with zipfile.ZipFile(original_path) as original, zipfile.ZipFile(candidate_path) as candidate:
                assert_shadow_programs_unchanged(original, candidate)

    def test_modified_shadow_program_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original_path = root / "original.zip"
            candidate_path = root / "candidate.zip"
            with zipfile.ZipFile(original_path, "w") as archive:
                archive.writestr("shaders/program/shadow.vsh", "original")
                archive.writestr("shaders/program/shadow.fsh", "original")
            with zipfile.ZipFile(candidate_path, "w") as archive:
                archive.writestr("shaders/program/shadow.vsh", "modified")
                archive.writestr("shaders/program/shadow.fsh", "original")
            with zipfile.ZipFile(original_path) as original, zipfile.ZipFile(candidate_path) as candidate:
                with self.assertRaisesRegex(RuntimeError, "must remain identical"):
                    assert_shadow_programs_unchanged(original, candidate)


if __name__ == "__main__":
    unittest.main()
