import unittest

from tools.build_compatibility_fix import (
    EXPECTED_SHA1,
    NEW_WATER_OUTPUTS,
    OLD_WATER_OUTPUTS,
    TERRAIN_WRAPPERS,
    WASH_CALL,
    WASH_NOOP,
    NEW_TBN_VSH,
    NEW_TBN_FSH,
    NEW_WATER_NORMAL_FLIP,
    NEW_NORMAL_INIT,
)


class PhotonWhitecapCompatibilityTests(unittest.TestCase):
    def test_pinned_to_clean_photon_v1_4(self):
        self.assertEqual(EXPECTED_SHA1, "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe")

    def test_water_foam_colour_remap_keeps_render_target_meanings(self):
        self.assertIn("location = 0) out vec4 fragment_color", NEW_WATER_OUTPUTS)
        self.assertIn("location = 1) out vec4 refraction_data", NEW_WATER_OUTPUTS)
        self.assertIn("RENDERTARGETS: 13,3", NEW_WATER_OUTPUTS)
        self.assertIn("RENDERTARGETS: 3,13", OLD_WATER_OUTPUTS)

    def test_prepack_wash_only_runs_for_explicit_terrain_wrapper(self):
        self.assertEqual(len(TERRAIN_WRAPPERS), 3)
        self.assertIn("#ifdef PHOTON_WHITECAP_GROUND", WASH_CALL)
        self.assertIn("whitecap_wash(base_color);", WASH_CALL)

    def test_appended_whitecap_wash_is_neutralized_after_host_main(self):
        self.assertIn("#define whitecap_wash(c) photon_whitecap_wash_noop(c)", WASH_NOOP)
        source = "void whitecap_hostMain() {\n" + WASH_CALL + "\n}\n" + WASH_NOOP
        wrapper = "\nvoid main() { whitecap_hostMain(); whitecap_wash(gbuffer_data_0); }\n"
        self.assertLess(source.index("whitecap_wash(base_color);"), source.index("#define whitecap_wash"))
        self.assertLess(source.index("#define whitecap_wash"), (source + wrapper).rindex("whitecap_wash(gbuffer_data_0)"))

    def test_output_mappings_do_not_allocate_extra_render_targets(self):
        combined = NEW_WATER_OUTPUTS + WASH_CALL + WASH_NOOP
        self.assertNotRegex(combined, r"colortex(?:1[7-9]|[2-9]\d)")

    def test_smooth_normal_and_tangent_preserve_flat_mapping_frame(self):
        self.assertIn("flat out mat3 tbn", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_normal", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_tangent", NEW_TBN_VSH)
        self.assertIn("flat in mat3 tbn", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_normal", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_tangent", NEW_TBN_FSH)
        self.assertIn("photon_water_normal = tbn[2]", NEW_WATER_NORMAL_FLIP)
        self.assertIn("photon_water_tangent = tbn[0]", NEW_WATER_NORMAL_FLIP)
        self.assertIn("photon_water_normal", NEW_NORMAL_INIT)
        self.assertIn("photon_water_tangent", NEW_NORMAL_INIT)


if __name__ == "__main__":
    unittest.main()
