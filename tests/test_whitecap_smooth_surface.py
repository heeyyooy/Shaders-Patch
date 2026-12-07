import unittest

from tools.build_whitecap_smooth_surface_test import (
    ANCHOR,
    EXPECTED_V6_SHA1,
    INSERT,
    SETTINGS,
    WATER_VERTEX,
)


class WhitecapSmoothSurfaceTests(unittest.TestCase):
    def test_is_pinned_to_working_v6_archive(self):
        self.assertEqual(EXPECTED_V6_SHA1, "87b98d309e8e55b046bf58dc627eb1868720986b")

    def test_only_the_water_vertex_shader_is_targeted(self):
        self.assertEqual(WATER_VERTEX, "shaders/program/gbuffers_all_translucent.vsh")
        self.assertIn("position_scene = position_scene + cameraPosition", ANCHOR)

    def test_restore_uses_whitecaps_saved_pre_lift_position(self):
        self.assertIn("whitecap_vRec.w > 0.5", INSERT)
        self.assertIn("whitecap_vRel.y + cameraPosition.y", INSERT)

    def test_preserves_whitecap_normal_and_foam_path(self):
        self.assertNotIn("irs_Normal", INSERT)
        self.assertNotIn("whitecap_vLook", INSERT)
        self.assertNotIn("whitecap_vRec =", INSERT)

    def test_does_not_edit_photon_water_settings(self):
        self.assertEqual(SETTINGS, "shaders/settings.glsl")


if __name__ == "__main__":
    unittest.main()
