import unittest

from tools.build_compatibility_fix import (
    EXPECTED_SHA1,
    NEW_SOLID_OUTPUTS,
    NEW_WATER_OUTPUTS,
    OLD_WATER_OUTPUTS,
    NEW_PACK_ANCHOR,
    NEW_DEFERRED_ALBEDO,
    NEW_TBN_VSH,
    NEW_TBN_FSH,
    NEW_WATER_NORMAL_FLIP,
    NEW_NORMAL_INIT,
)


class PhotonWhitecapCompatibilityV6Tests(unittest.TestCase):
    def test_pinned_to_clean_photon_v1_4(self):
        self.assertEqual(EXPECTED_SHA1, "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe")

    def test_first_fragment_output_is_whitecap_safe_albedo(self):
        self.assertIn("layout(location = 0) out vec4 whitecap_ground_color;", NEW_SOLID_OUTPUTS)
        self.assertIn("layout(location = 1) out vec4 gbuffer_data_0;", NEW_SOLID_OUTPUTS)
        self.assertIn("layout(location = 2) out vec4 gbuffer_data_1;", NEW_SOLID_OUTPUTS)
        self.assertIn("RENDERTARGETS: 17,1,2", NEW_SOLID_OUTPUTS)

    def test_no_direct_whitecap_function_call_is_required_in_photon_host(self):
        self.assertNotIn("whitecap_wash(", NEW_PACK_ANCHOR)
        self.assertIn("whitecap_ground_color = vec4(base_color.rgb, 1.0);", NEW_PACK_ANCHOR)

    def test_deferred_shader_uses_washed_colour_but_preserves_packed_data(self):
        self.assertIn("texelFetch(colortex17, texel, 0)", NEW_DEFERRED_ALBEDO)
        self.assertIn("if (!is_lod && whitecap_ground.a > 0.5)", NEW_DEFERRED_ALBEDO)
        self.assertIn("uint material_mask = uint(255.0 * data[1].y);", NEW_DEFERRED_ALBEDO)
        self.assertNotIn("whitecap_wash(", NEW_DEFERRED_ALBEDO)

    def test_water_foam_remains_on_visible_colour_attachment(self):
        self.assertIn("location = 0) out vec4 fragment_color", NEW_WATER_OUTPUTS)
        self.assertIn("location = 1) out vec4 refraction_data", NEW_WATER_OUTPUTS)
        self.assertIn("RENDERTARGETS: 13,3", NEW_WATER_OUTPUTS)
        self.assertIn("RENDERTARGETS: 3,13", OLD_WATER_OUTPUTS)

    def test_smooth_water_varyings_keep_flat_projection_frame(self):
        self.assertIn("flat out mat3 tbn", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_normal", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_tangent", NEW_TBN_VSH)
        self.assertIn("flat in mat3 tbn", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_normal", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_tangent", NEW_TBN_FSH)
        self.assertIn("photon_water_normal = tbn[2]", NEW_WATER_NORMAL_FLIP)
        self.assertIn("photon_water_tangent = tbn[0]", NEW_WATER_NORMAL_FLIP)
        self.assertIn("photon_smooth_tbn", NEW_NORMAL_INIT)


if __name__ == "__main__":
    unittest.main()
