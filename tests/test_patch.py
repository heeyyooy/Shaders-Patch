import re
import unittest

from tools.apply_patch import EXPECTED_SHA1, NEW_BLOCK, OLD_BLOCK, TARGET


class WhitecapPhotonPatchTests(unittest.TestCase):
    def test_fragment_colour_is_first_output(self):
        outputs = {
            int(location): name
            for location, name in re.findall(
                r"layout\s*\(\s*location\s*=\s*(\d+)\s*\)\s*out\s+vec4\s+(\w+)\s*;",
                NEW_BLOCK,
            )
        }
        self.assertEqual(outputs, {0: "fragment_color", 1: "refraction_data"})

    def test_render_target_semantics_are_preserved(self):
        self.assertIn("/* RENDERTARGETS: 13,3 */", NEW_BLOCK)
        self.assertIn("/* RENDERTARGETS: 3,13 */", OLD_BLOCK)

    def test_patch_is_pinned_to_official_photon_v1_4(self):
        self.assertEqual(EXPECTED_SHA1, "96c7730f5891a42e39bbf1f0f5a98fa99628a7fe")
        self.assertEqual(TARGET, "shaders/program/gbuffers_all_translucent.fsh")


if __name__ == "__main__":
    unittest.main()
