import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_smooth_water_interpolation import (
    FRAGMENT_INCLUDE,
    LIT_FRAGMENT,
    LIT_VERTEX,
    MACRO_LINE,
    PATCHED_FILES,
    VERTEX_INCLUDE,
    WATER_FRAGMENT_ENTRYPOINTS,
    WATER_VERTEX_ENTRYPOINTS,
    build,
    patch_members,
)

LIT_VERTEX_FIXTURE = """#version 150 compatibility
flat out uint perFace;
void main() {
    float3 worldNormal = FetchWorldNormal();
    float3 worldTangent = FetchWorldTangent();
    bool handedness = FetchTangentHandedness();
    uint materialID = FetchMaterialID(worldNormal, currentRenderedItemId);
    perFace = EncodePerFace(worldNormal, worldTangent, handedness, materialID);
}
"""

LIT_FRAGMENT_FIXTURE = """#version 150 compatibility
flat in uint perFace;
void main() {
    uint materialID = DecodePerFaceMaterialID(perFace);
    float3 worldNormal = DecodePerFaceWorldNormal(perFace);

    float4 surfaceColor;
}
"""

WATER_VERTEX_FIXTURE = """#version 150 compatibility
#define NORMALS_ARE_IN_WORLD_SPACE
#include "program/world/lit.vsh"
"""

WATER_FRAGMENT_FIXTURE = """#version 150 compatibility
#define TRANSLUCENT
#include "program/world/lit.fsh"
"""


def make_members():
    members = {
        LIT_VERTEX: LIT_VERTEX_FIXTURE.encode(),
        LIT_FRAGMENT: LIT_FRAGMENT_FIXTURE.encode(),
        "untouched.txt": b"unchanged",
    }
    for name in WATER_VERTEX_ENTRYPOINTS:
        members[name] = WATER_VERTEX_FIXTURE.encode()
    for name in WATER_FRAGMENT_ENTRYPOINTS:
        members[name] = WATER_FRAGMENT_FIXTURE.encode()
    return members


class SmoothWaterInterpolationTests(unittest.TestCase):
    def test_only_shared_lit_and_water_entrypoints_are_changed(self):
        original = make_members()
        patched = patch_members(original)
        changed = {name for name in original if original[name] != patched[name]}
        self.assertEqual(changed, set(PATCHED_FILES))
        self.assertEqual(patched["untouched.txt"], original["untouched.txt"])

    def test_regular_and_dh_water_programs_enable_the_varying(self):
        patched = patch_members(make_members())
        for name in WATER_VERTEX_ENTRYPOINTS:
            text = patched[name].decode()
            self.assertEqual(text.count(MACRO_LINE), 1)
            self.assertLess(text.index(MACRO_LINE), text.index(VERTEX_INCLUDE))
        for name in WATER_FRAGMENT_ENTRYPOINTS:
            text = patched[name].decode()
            self.assertEqual(text.count(MACRO_LINE), 1)
            self.assertLess(text.index(MACRO_LINE), text.index(FRAGMENT_INCLUDE))

    def test_vertex_exports_whitecap_normal_as_smooth_varying(self):
        patched = patch_members(make_members())
        text = patched[LIT_VERTEX].decode()
        self.assertIn("out float3 smoothWaterNormal;", text)
        self.assertIn("smoothWaterNormal = worldNormal;", text)
        self.assertIn("perFace = EncodePerFace(worldNormal, worldTangent, handedness, materialID);", text)

    def test_fragment_uses_smooth_normal_only_for_water(self):
        patched = patch_members(make_members())
        text = patched[LIT_FRAGMENT].decode()
        self.assertIn("in float3 smoothWaterNormal;", text)
        self.assertIn("if (materialID == WATER)", text)
        self.assertIn("worldNormal = normalize(smoothWaterNormal);", text)
        self.assertIn("DecodePerFaceMaterialID(perFace)", text)

    def test_non_water_materials_keep_the_packed_per_face_normal(self):
        patched = patch_members(make_members())
        text = patched[LIT_FRAGMENT].decode()
        self.assertIn("if (materialID == WATER) {", text)
        self.assertIn("float3 worldNormal = DecodePerFaceWorldNormal(perFace);", text)

    def test_builder_preserves_original_zip_and_checks_crc(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.zip"
            output = root / "Smooth-Water-edit-of-coderbot-Steadfast.zip"
            with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, content in make_members().items():
                    archive.writestr(name, content)

            before = source.read_bytes()
            build(source, output)

            self.assertEqual(source.read_bytes(), before)
            with zipfile.ZipFile(output, "r") as archive:
                self.assertIsNone(archive.testzip())
                changed = {
                    name for name, content in make_members().items()
                    if archive.read(name) != content
                }
                self.assertEqual(changed, set(PATCHED_FILES))

    def test_rejects_wrong_or_already_patched_shader_layout(self):
        members = make_members()
        members[LIT_VERTEX] = b"#version 150\n// unexpected shader layout\n"
        with self.assertRaises(ValueError):
            patch_members(members)


if __name__ == "__main__":
    unittest.main()
