# Photon v1.4 × Whitecap 2.4.2 — water face-TBN fix investigation

## Compatibility baseline: v6

The working v6 build fixes the Whitecap beach wash without overwriting Photon's packed terrain G-buffer. It also forwards Whitecap's per-vertex tilted normal and tangent as smooth varyings for Photon lighting, reflections, absorption, and shadow calculations. The user confirmed the v6 beach/sand result is correct.

## Remaining water artifact

The remaining square/triangle pattern occurs on Photon water when Whitecap's shaderPackShading is enabled. The user reports that the same Whitecap configuration works with BSL, Complementary Reimagined, and MakeUp UltraFast. Reducing shaderPackShading to 0.0 hides the pattern but also removes the volumetric appearance of ocean waves; this setting must remain unchanged.

### Source-level cause identified

Whitecap's generated Iris water vertex shader calls whitecap_hostVertex() immediately after _vert_init(). whitecap_hostVertex() tilts irs_Normal and irs_Tangent according to the Whitecap wave slope. Photon then constructs tbn from those already-tilted values.

Photon declares its tbn varying as flat out mat3 tbn. That qualifier deliberately prevents interpolation across triangle vertices. The original intent is to keep a stable block-face basis for water classification, UV projection, and flow direction. But after Whitecap changes the vertex normals before Photon constructs the matrix, the flat TBN is no longer a stable geometric face basis: each triangle receives one provoking vertex's wave-tilted frame. Neighbouring triangles can therefore use different projection/classification frames, producing a visible triangle pattern even though v6 already smooth-interpolates the lighting normal.

## v9 test: separate face orientation from wave shading

The v9 candidate starts from the exact working v6 archive (SHA-1 87b98d309e8e55b046bf58dc627eb1868720986b) and changes only:

shaders/program/gbuffers_all_translucent.fsh

It introduces a separate photon_face_tbn for the flat face basis:

- For horizontal water faces, it restores the face normal to the block's up/down axis and snaps the tangent to the dominant horizontal block axis. This removes Whitecap's per-vertex tilt from the flat projection/classification frame.
- Photon continues to use photon_smooth_tbn (the smooth Whitecap normal/tangent varying) for lighting, normal detail composition, shadowing, specular reflections, and water absorption.
- UV projection, flowing-water classification, and flow direction use the stable photon_face_tbn.
- Whitecap displacement, shaderPackShading, Whitecap foam, Photon's WATER_DISPLACEMENT, WATER_WAVES, and all v6 beach compatibility changes are left untouched.

This is a targeted test candidate, not yet a user-confirmed final fix. It does not attempt to add geometry subdivision or disable wave shading.

## Build v9

Run from the repository root:

    python tools/build_water_face_tbn_test.py Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip Photon_v1.4_Whitecap_Water_FaceTBN_Test_v9.zip

The builder requires the exact v6 SHA-1, verifies all insertion anchors, changes only the water fragment shader, checks that Photon water displacement and fragment-level water waves remain enabled, and validates the output ZIP CRC.

## Test procedure

Install the v9 ZIP with Whitecap 2.4.2 and the same shader options/world/position used for v6. Keep shaderPackShading at its normal value. Compare the same water surface in v6 and v9.

- If the grid disappears while the volumetric waves remain, the polluted flat TBN was the cause and this face-frame separation is the fix.
- If it remains, the next investigation should inspect other Photon consumers of the flat TBN and the actual generated GLSL for this shader variant.

The local ZIP has passed structural/CRC checks and the repository unit tests. Live Iris compilation and in-game appearance are not verified yet.

## Repository contents

- tools/build_compatibility_fix.py — v6 compatibility build.
- tools/build_smooth_water_test.py — v7 historical experiment; inconclusive and not a fix.
- tools/build_whitecap_smooth_surface_test.py — v8 historical experiment; invalid for the user's shader variant and not recommended.
- tools/build_water_face_tbn_test.py — v9 build script.
- patches/photon-v1.4-whitecap-water-face-tbn-v9.patch — fragment-shader patch for review.
- tests/test_compatibility.py — v6 regression tests.
- tests/test_water_face_tbn.py — v9 patch tests.
