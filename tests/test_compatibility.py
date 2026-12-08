import unittest

from tools.build_compatibility_fix import (
    EXPECTED_SHA1,
    NEW_SOLID_OUTPUTS,
    NEW_ALBEDO_PACK,
    NEW_DEFERRED_ALBEDO,
    NEW_WATER_OUTPUTS,
    NEW_TBN_VSH,
    NEW_TBN_FSH,
    NEW_NORMAL_FLIP,
    NEW_NORMAL_INIT,
    VOXY_DRAWS_EXPECTED,
    VOXY_READ_EXPECTED,
)


class PhotonWhitecapCompatibilityTests(unittest.TestCase):
    def test_pinned_to_clean_official_photon_v1_4(self):
        self.assertEqual(EXPECTED_SHA1, "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe")

    def test_voxy_whitecap_marker_uses_colortex16_without_remapping_its_water_gbuffer(self):
        self.assertIn("#ifdef VOXY", NEW_SOLID_OUTPUTS)
        self.assertIn("layout(location = 0) out vec4 whitecap_ground_color;", NEW_SOLID_OUTPUTS)
        self.assertIn("layout(location = 1) out vec4 gbuffer_data_0;", NEW_SOLID_OUTPUTS)
        self.assertIn("/* RENDERTARGETS: 16,1 */", NEW_SOLID_OUTPUTS)
        self.assertIn("whitecap_ground_color = vec4(base_color.rgb, 0.0);", NEW_ALBEDO_PACK)
        self.assertIn("whitecap_ground_color", NEW_SOLID_OUTPUTS.split("#else", 1)[0])

    def test_no_lod_whitecap_marker_uses_colortex15_only(self):
        self.assertIn("RENDERTARGETS: 15,1", NEW_SOLID_OUTPUTS)
        self.assertIn("whitecap_ground_color = vec4(base_color.rgb, 1.0);", NEW_ALBEDO_PACK)
        self.assertNotIn("colortex16", NEW_ALBEDO_PACK)
        self.assertNotIn("colortex17", NEW_SOLID_OUTPUTS + NEW_DEFERRED_ALBEDO)

    def test_deferred_reads_voxy_marker_with_water_depth_guard_and_no_lod_marker(self):
        self.assertIn("#if defined VOXY", NEW_DEFERRED_ALBEDO)
        self.assertIn("texelFetch(colortex16, texel, 0)", NEW_DEFERRED_ALBEDO)
        self.assertIn("vxDepthTexTrans", NEW_DEFERRED_ALBEDO)
        self.assertIn("voxy_translucent_depth >= 1.0", NEW_DEFERRED_ALBEDO)
        self.assertIn("max_of(whitecap_ground.rgb) > eps", NEW_DEFERRED_ALBEDO)
        self.assertIn("#elif !defined LOD_MOD_ACTIVE", NEW_DEFERRED_ALBEDO)
        self.assertIn("texelFetch(colortex15, texel, 0)", NEW_DEFERRED_ALBEDO)
        self.assertIn("uint material_mask = uint(255.0 * data[1].y);", NEW_DEFERRED_ALBEDO)

    def test_voxy_keeps_original_water_gbuffer(self):
        self.assertIn('"translucentDrawBuffers": [', VOXY_DRAWS_EXPECTED)
        self.assertEqual(VOXY_DRAWS_EXPECTED.splitlines()[1].strip(), "13,")
        self.assertEqual(VOXY_DRAWS_EXPECTED.splitlines()[2].strip(), "16")
        self.assertIn("colortex16", VOXY_READ_EXPECTED)
        self.assertNotIn("colortex2", VOXY_READ_EXPECTED)
        self.assertIn("RENDERTARGETS: 16,1", NEW_SOLID_OUTPUTS)
        self.assertIn("whitecap_ground_color = vec4(base_color.rgb, 0.0);", NEW_ALBEDO_PACK)
        self.assertIn("gbuffer_data_1", NEW_SOLID_OUTPUTS)

    def test_water_foam_colour_mapping_is_correct(self):
        self.assertIn("location = 0) out vec4 fragment_color", NEW_WATER_OUTPUTS)
        self.assertIn("location = 1) out vec4 refraction_data", NEW_WATER_OUTPUTS)
        self.assertIn("RENDERTARGETS: 13,3", NEW_WATER_OUTPUTS)

    def test_smooth_water_varyings_keep_flat_projection_frame(self):
        self.assertIn("flat out mat3 tbn", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_normal", NEW_TBN_VSH)
        self.assertIn("out vec3 photon_water_tangent", NEW_TBN_VSH)
        self.assertIn("flat in mat3 tbn", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_normal", NEW_TBN_FSH)
        self.assertIn("in vec3 photon_water_tangent", NEW_TBN_FSH)
        self.assertIn("photon_water_normal = tbn[2]", NEW_NORMAL_FLIP)
        self.assertIn("photon_water_tangent = tbn[0]", NEW_NORMAL_FLIP)
        self.assertIn("photon_smooth_tbn", NEW_NORMAL_INIT)


if __name__ == "__main__":
    unittest.main()
