import unittest

from tools.build_water_face_tbn_test import (
    BASE_REQUIRED_MARKERS,
    V6_REQUIRED_FILES,
    VOXY_DRAWS_EXPECTED,
    VOXY_READ_EXPECTED,
    validate_v6_compatibility_sources,
    FACE_TBN_ANCHOR,
    FACE_TBN_INSERT,
    REPLACEMENTS,
    WATER_FRAGMENT,
    patch_shader,
)


class WaterFaceTbnTests(unittest.TestCase):
    def test_requires_the_corrected_v6_voxy_safe_render_target_layout(self):
        self.assertIn("16", VOXY_DRAWS_EXPECTED)
        self.assertIn("colortex16", VOXY_READ_EXPECTED)
        self.assertIn("shaders/program/c1_blend_layers.fsh", V6_REQUIRED_FILES)
        self.assertIn("shaders/program/voxy.json", V6_REQUIRED_FILES)

    def test_validates_all_corrected_v6_markers(self):
        source_texts = {
            path: "\\n".join(markers)
            for path, markers in BASE_REQUIRED_MARKERS.items()
        }
        validate_v6_compatibility_sources(source_texts)
        source_texts["shaders/program/voxy.json"] = '"translucentDrawBuffers": [13, 2]'
        with self.assertRaises(ValueError):
            validate_v6_compatibility_sources(source_texts)

    def test_targets_only_the_translucent_water_fragment(self):
        self.assertEqual(WATER_FRAGMENT, "shaders/program/gbuffers_all_translucent.fsh")

    def test_rebuilds_stable_face_frame_from_tilted_flat_tbn(self):
        self.assertIn("mat3 photon_face_tbn = tbn;", FACE_TBN_INSERT)
        self.assertIn("vec3 face_normal = vec3(0.0, sign(tbn[2].y), 0.0);", FACE_TBN_INSERT)
        self.assertIn("vec3 face_tangent", FACE_TBN_INSERT)
        self.assertIn("photon_face_tbn = mat3(face_tangent, face_bitangent, face_normal);", FACE_TBN_INSERT)

    def test_water_projection_and_classification_use_stable_frame(self):
        replacements = dict(REPLACEMENTS)
        self.assertEqual(replacements["            vec3 flat_normal = tbn[2];"],
                         "            vec3 flat_normal = photon_face_tbn[2];")
        self.assertEqual(replacements["            mat3 tbn_fixed = tbn;"],
                         "            mat3 tbn_fixed = photon_face_tbn;")
        self.assertEqual(replacements["#define tbn_fixed tbn"],
                         "#define tbn_fixed photon_face_tbn")
        self.assertIn("flat_normal.y > 0.99", replacements["            if (normal.y > 0.99) {"])

    def test_smooth_whitecap_normals_remain_separate_for_shading(self):
        self.assertEqual(FACE_TBN_INSERT.splitlines()[0], FACE_TBN_ANCHOR.rstrip("\n"))
        self.assertIn("mat3 photon_face_tbn = tbn;", FACE_TBN_INSERT)
        self.assertNotIn("WATER_DISPLACEMENT", FACE_TBN_INSERT)
        self.assertNotIn("WATER_WAVES", FACE_TBN_INSERT)

    def test_patch_is_deterministic_and_single_insertion(self):
        source = "\n".join([
            FACE_TBN_ANCHOR.rstrip("\n"),
            REPLACEMENTS[0][0],
            REPLACEMENTS[1][0],
            REPLACEMENTS[2][0],
            REPLACEMENTS[3][0],
        ]) + "\n"
        patched = patch_shader(source)
        self.assertEqual(patched, patch_shader(source))
        self.assertEqual(patched.count("mat3 photon_face_tbn = tbn;"), 1)
        for _, replacement in REPLACEMENTS:
            self.assertIn(replacement, patched)


if __name__ == "__main__":
    unittest.main()
