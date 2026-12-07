import unittest

from tools.build_water_face_tbn_test import (
    EXPECTED_V6_SHA1,
    FACE_TBN_ANCHOR,
    FACE_TBN_INSERT,
    REPLACEMENTS,
    WATER_FRAGMENT,
    patch_shader,
)


class WaterFaceTbnTests(unittest.TestCase):
    def test_is_pinned_to_the_working_v6_archive(self):
        self.assertEqual(EXPECTED_V6_SHA1, "87b98d309e8e55b046bf58dc627eb1868720986b")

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
