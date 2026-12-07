import unittest

from tools.build_smooth_water_test import (
    EXPECTED_V6_SHA1,
    OLD,
    NEW,
    WATER_WAVES,
)


class SmoothWaterDiagnosticTests(unittest.TestCase):
    def test_is_pinned_to_the_working_v6_archive(self):
        self.assertEqual(EXPECTED_V6_SHA1, "87b98d309e8e55b046bf58dc627eb1868720986b")

    def test_only_photon_geometry_displacement_is_disabled(self):
        self.assertIn("WATER_DISPLACEMENT", OLD)
        self.assertTrue(NEW.startswith("//#define WATER_DISPLACEMENT"))

    def test_photon_fragment_wave_shading_remains_enabled(self):
        self.assertEqual(WATER_WAVES, "  #define WATER_WAVES\n")


if __name__ == "__main__":
    unittest.main()
