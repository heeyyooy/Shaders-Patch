# Photon v1.4 × Whitecap 2.4.2 compatibility and smooth-water investigation

This repository contains the working v6 compatibility build and isolated experiments for the remaining faceted water surface on NeoForge 1.21.1 / Iris.

## Working compatibility fix (v6)

v6 fixes two independent integration problems:

- Whitecap's foam injection was targeting the wrong GLSL output in Photon's water pass. v6 remaps the outputs while keeping the colour and refraction render-target attachments intact.
- Whitecap's shoreline wash must not overwrite Photon's packed terrain G-buffer. v6 routes a separate ordinary albedo output through Whitecap while retaining Photon's material, normal, and light data.

v6 also adds smoothly interpolated water normal/tangent varyings. The user confirmed that the shoreline colour/foam compatibility issue is fixed.

## Remaining issue: visible water facets

The user reports that square/triangular facets are also visible with the unmodified official Photon v1.4 ZIP when Whitecap is enabled. Therefore these facets were not introduced by the v6 compatibility patch.

### What the source shows

Whitecap's Iris integration inserts a whitecap_hostVertex() hook into the shader-pack water vertex shader. The hook:

1. Saves the original vertex position in whitecap_vRel.
2. Calls whitecap_Lift(...) to calculate the wave height and slope for that vertex.
3. Adds the height directly to _vert_position.y.
4. Tilts the vertex normal and exports the foam data.

Whitecap's own shader source describes its foreign-shader displacement as being evaluated at one block corner. In the normal Sodium water mesh, this means the existing block water vertices are moved, but the mesh is not subdivided into smaller patches. The triangles that already make up the water quads can therefore become visible as the wave height changes across their corners.

There is also a constraint in Whitecap's Iris integration: when an existing geometry or tessellation stage is present, it does not enable its normal fragment-foam varying path. A geometry-stage solution cannot simply be added to Photon without also preserving that interface.

### Why the v7 experiment was inconclusive

v7 disabled only Photon's own WATER_DISPLACEMENT. It did not prevent Whitecap's whitecap_hostVertex() hook from moving the water vertices. The continued facets in v7 therefore do not rule out Whitecap's vertex lift. Do not treat v7 as a fix or as proof that Whitecap is not responsible.

## v8 experiment: remove Whitecap's geometric lift only

The v8 test starts from the working v6 archive and modifies only:

shaders/program/gbuffers_all_translucent.vsh

After Whitecap has saved the original vertex in whitecap_vRel and applied its lift, the test restores the water vertex's original world-space Y position for vertices marked as lifted by whitecap_vRec.w.

It deliberately preserves:

- Whitecap's animated vertex-normal tilt;
- Whitecap's foam varyings and fragment foam;
- Photon's own WATER_DISPLACEMENT;
- Photon's WATER_WAVES and WATER_PARALLAX;
- the v6 terrain and water compatibility changes.

This isolates Whitecap's geometric height change. The visible movement will come from the preserved normal animation and Photon's own water animation, rather than Whitecap physically lifting the mesh.

Runtime limitation: this is a diagnostic ZIP, not a confirmed final fix. It uses whitecap_vRel and whitecap_vRec, which are supplied by Whitecap 2.4.2's Iris shader-pack foam integration. Keep shader-pack foam enabled for this test.

### Build v8

The builder is pinned to the exact working v6 input SHA-1:

87b98d309e8e55b046bf58dc627eb1868720986b

Run from the repository root:

    python tools/build_whitecap_smooth_surface_test.py Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip Photon_v1.4_Whitecap_SmoothSurface_Test_v8.zip

The builder verifies the input archive, required v6 hooks, single insertion point, unchanged Photon's water settings, and output ZIP CRC.

### How to interpret the in-game test

- Facets disappear: Whitecap's geometric vertex lift is the source. A permanent profile can keep Whitecap's normal/foam behaviour while replacing geometric movement with smooth shading.
- Facets remain: Whitecap's geometric lift is not the only cause. The next investigation should isolate Photon's native WATER_DISPLACEMENT and the normal/shading interpolation separately.

The v8 ZIP has passed local structural checks and five unit tests. It has not yet been verified in-game or through a live Iris shader compilation.

## Repository files

- tools/build_compatibility_fix.py — v6 compatibility builder.
- tools/check_compatibility_dump.py — v6 runtime dump verifier.
- tools/build_smooth_water_test.py — earlier v7 experiment; retained for history, but inconclusive for the reason above.
- tools/build_whitecap_smooth_surface_test.py — v8 Whitecap-lift isolation builder.
- tests/test_compatibility.py — v6 structural regression checks.
- tests/test_smooth_water.py — v7 experiment checks.
- tests/test_whitecap_smooth_surface.py — v8 structural checks.
