# Photon v1.4 × Whitecap 2.4.2 — smooth water investigation

The working v6 compatibility build restores Whitecap beach wash without damaging Photon’s packed G-buffer and adds smooth water normal/tangent varyings. The remaining user-reported issue is a visibly faceted / quad-triangle water surface while Whitecap displaces the mesh.

## Confirmed cause candidate in v6 settings

The official Photon v1.4 settings carried into v6 enable both:
- `WATER_DISPLACEMENT`: Photon’s own small per-vertex geometric displacement (`get_water_displacement` in `include/vertex/displacement.glsl`);
- `WATER_WAVES`: Photon’s fragment-level wave-normal / surface detail path.

Whitecap independently displaces the water vertices through its Iris integration. Therefore v6 can run **two separate vertex-height functions on the same water mesh**, with Whitecap’s much larger displacement layered over Photon’s block-scale Gerstner displacement. Photon’s `WATER_WAVES` option is separate: it provides normal/texture detail and can remain enabled.

The next diagnostic changes only one setting: it disables Photon `WATER_DISPLACEMENT`, leaving Whitecap as the single owner of geometric movement. It retains Photon `WATER_WAVES`, `WATER_PARALLAX`, its water material, reflections, absorption, and the complete v6 compatibility GLSL.

## Build the v7 smooth-water test

The builder is pinned to the working v6 ZIP SHA-1:

`87b98d309e8e55b046bf58dc627eb1868720986b`

Run from the repository root:

```bash
python tools/build_smooth_water_test.py Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip Photon_v1.4_Whitecap_SmoothWater_Test_v7.zip
```

Only `shaders/settings.glsl` is changed. The builder verifies that:
- `WATER_DISPLACEMENT` is disabled;
- `WATER_WAVES` remains enabled;
- v6 terrain and water compatibility files are unchanged;
- the resulting ZIP passes CRC validation.

## In-game test

Select `Photon_v1.4_Whitecap_SmoothWater_Test_v7.zip` and compare the same body of water to the working v6 build.

- If the squares/triangles become less visible, the secondary Photon displacement was adding a second, conflicting geometry wave. The permanent compatibility profile should disable only `WATER_DISPLACEMENT`.
- If there is no visible improvement, the remaining facets are from Whitecap's displacement on the existing Sodium water mesh (one evaluated height per mesh vertex). The next solution will need a per-fragment analytic wave normal or higher-density geometry; simply changing normal interpolation has already been attempted in v6.

Do not re-enable or disable `WATER_WAVES` during this test: it is deliberately preserved to keep Photon’s surface detail.

## Repository files

- `tools/build_compatibility_fix.py` — working v6 compatibility builder.
- `tools/check_compatibility_dump.py` — v6 runtime dump verifier.
- `tools/build_smooth_water_test.py` — single-setting v7 smooth-water diagnostic.
- `tests/test_compatibility.py` — v6 structural regression checks.
- `tests/test_smooth_water.py` — v7 diagnostic checks.
