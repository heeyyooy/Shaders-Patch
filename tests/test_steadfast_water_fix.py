import unittest

from tools.build_steadfast_whitecap_water_fix import (
    EXPECTED_SHA1,
    LIT_FSH,
    LIT_VSH,
    LIT_VOXY_FSH,
    TRANSLUCENT_SLANG,
    PARALLAX_CALL_NEW_1,
    PARALLAX_CALL_NEW_2,
    PARALLAX_CALL_OLD_1,
    PARALLAX_CALL_OLD_2,
    PARALLAX_FACE_TEST_NEW,
    PARALLAX_FACING_NEW,
    PARALLAX_SIGNATURE_ANCHOR,
    TRANSLUCENT_SIGNATURE_ANCHOR,
    WATER_TBN_NEW,
    WAVE_NORMAL_ANCHOR,
    WORLD_NORMAL_ANCHOR,
    PER_FACE_ANCHOR,
    PER_FACE_INSERT,
    VARYING_OUT_ANCHOR,
    VARYING_IN_ANCHOR,
    TRANSLUCENT_CALL_ANCHOR,
    patch_lit_vsh,
    patch_lit_fsh,
    patch_lit_voxy_fsh,
    patch_translucent_slang,
    VOXY_TRANSLUCENT_CALL_ANCHOR,
    VOXY_TRANSLUCENT_CALL_INSERT,
    git_blob_sha1,
)


class SteadfastWhitecapWaterTests(unittest.TestCase):
    def test_git_blob_sha1_uses_git_object_header(self):
        # Known Git object ID for an empty blob.
        self.assertEqual(
            git_blob_sha1(b""),
            "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
        )

    def test_is_pinned_to_the_official_090_release_sources(self):
        self.assertEqual(LIT_VSH, "shaders/program/world/lit.vsh")
        self.assertEqual(LIT_FSH, "shaders/program/world/lit.fsh")
        self.assertEqual(
            TRANSLUCENT_SLANG,
            "shaders/environment/lighting/translucent.slang",
        )
        self.assertEqual(LIT_VOXY_FSH, "shaders/program/world/lit_voxy.fsh")
        self.assertEqual(len(EXPECTED_SHA1), 4)
        self.assertEqual(
            EXPECTED_SHA1[LIT_VSH],
            "1cc30aa2a7261277b3d584fa5aeb98eadaa85e5e",
        )
        self.assertEqual(
            EXPECTED_SHA1[LIT_FSH],
            "18e6a36e424466eb59fd0a757d57e3e567de2e40",
        )
        self.assertEqual(
            EXPECTED_SHA1[LIT_VOXY_FSH],
            "7c4b1a6e1830db3475b259a276861544fc9ef9ef",
        )

    def test_vertex_shader_exports_smooth_whitecap_normal(self):
        source = "\n".join([
            VARYING_OUT_ANCHOR.rstrip("\n"),
            WORLD_NORMAL_ANCHOR.rstrip("\n"),
            PER_FACE_ANCHOR.rstrip("\n"),
        ]) + "\n"
        patched = patch_lit_vsh(source)
        self.assertIn("out float3 whitecapWaterNormal;", patched)
        self.assertIn("whitecapWaterNormal = worldNormal;", patched)

    def test_only_top_water_faces_get_stable_axis_aligned_per_face_data(self):
        source = "\n".join([
            VARYING_OUT_ANCHOR.rstrip("\n"),
            WORLD_NORMAL_ANCHOR.rstrip("\n"),
            PER_FACE_ANCHOR.rstrip("\n"),
        ]) + "\n"
        patched = patch_lit_vsh(source)
        self.assertIn("materialID == WATER", patched)
        self.assertIn("at_midBlock.y < -23.0", patched)
        self.assertIn("faceNormal = float3(0.0, 1.0, 0.0);", patched)
        self.assertIn("EncodePerFace(faceNormal, faceTangent", patched)
        self.assertNotIn(
            "EncodePerFace(worldNormal, worldTangent, handedness, materialID)",
            patched,
        )
        self.assertNotIn("WATER_DISPLACEMENT", PER_FACE_INSERT)

    def test_voxy_fragment_shader_supplies_the_new_normal_parameter(self):
        source = (
            VOXY_TRANSLUCENT_CALL_ANCHOR
        )
        patched = patch_lit_voxy_fsh(source)
        self.assertEqual(patched, VOXY_TRANSLUCENT_CALL_INSERT)
        self.assertEqual(patched.count("worldNormal,"), 2)
        self.assertIn("cameraRelativePos,", patched)

    def test_fragment_shader_receives_and_forwards_smooth_normal(self):
        source = "\n".join([
            VARYING_IN_ANCHOR.rstrip("\n"),
            TRANSLUCENT_CALL_ANCHOR.rstrip("\n"),
        ]) + "\n"
        patched = patch_lit_fsh(source)
        self.assertIn("in float3 whitecapWaterNormal;", patched)
        self.assertIn("whitecapWaterNormal,", patched)
        self.assertIn("cameraRelativePos,", patched)

    def test_translucent_water_uses_smooth_normal_for_water_frame(self):
        source = "\n".join([
            PARALLAX_SIGNATURE_ANCHOR.rstrip("\n"),
            "abs(float(worldNormal.y > 0.9999))",
            "float facing = worldNormal.y >= 0.0 ? 1.0 : -1.0;",
            TRANSLUCENT_SIGNATURE_ANCHOR.rstrip("\n"),
            WAVE_NORMAL_ANCHOR.rstrip("\n"),
            "WaterTBN(worldNormal, worldTangent, worldBinormal);",
            PARALLAX_CALL_OLD_1.rstrip("\n"),
            PARALLAX_CALL_OLD_2.rstrip("\n"),
        ]) + "\n"
        patched = patch_translucent_slang(source)
        self.assertIn("float3 worldFaceNormal,", patched)
        self.assertIn("float3 waveNormal,", patched)
        self.assertIn(PARALLAX_FACE_TEST_NEW, patched)
        self.assertIn(PARALLAX_FACING_NEW, patched)
        self.assertIn(WATER_TBN_NEW, patched)
        self.assertIn("normalize(whitecapWaterNormal)", patched)
        self.assertIn(PARALLAX_CALL_NEW_1, patched)
        self.assertIn(PARALLAX_CALL_NEW_2, patched)

    def test_mismatched_source_fragments_fail_closed(self):
        with self.assertRaises(ValueError):
            patch_lit_vsh("flat out uint perFace;\n")
        with self.assertRaises(ValueError):
            patch_lit_fsh("flat in uint perFace;\n")


if __name__ == "__main__":
    unittest.main()
