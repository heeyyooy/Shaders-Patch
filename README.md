# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Reported setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy.

## Runtime findings

### Water fragment output remap

The first runtime dump showed Whitecap injecting `whitecap_foam(refraction_data)`, while Photon uses that output to carry encoded water-normal/refraction information. The water-output remap changes this to `whitecap_foam(fragment_color)`. A later dump confirmed that generated GLSL change, but the user reported that the shoreline bands remained. This remap alone is not the complete fix.

### Terrain wash and packed Photon G-buffer

The earlier terrain dump showed Whitecap injecting `whitecap_wash(gbuffer_data_0)`. Photon v1.4's `gbuffer_data_0` is a packed data output, not a regular RGBA colour buffer:

```glsl
gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);
gbuffer_data_0.y = pack_unorm_2x8(base_color.b, material_mask);
gbuffer_data_0.z = pack_unorm_2x8(encode_unit_vector(tbn[2]));
gbuffer_data_0.w = pack_unorm_2x8(adjusted_light_levels);
```

Whitecap's wash routine treats the supplied vec4 as an ordinary colour and modifies `c.rgb`. That is a credible source of G-buffer corruption. However, the user reports that the **NoTerrainWash test archive did not remove the bands**.

### Critical verification gap

The currently available diagnostic dump was captured before the NoTerrainWash test. It still contains `whitecap_wash(gbuffer_data_0)`, so it cannot tell us whether the marker in the test build successfully suppressed the terrain hook.

Whitecap 2.4.2's own `ForeignPatch.fragment()` checks for the exact marker string `/* whitecap:foreign */` in the fragment source and returns without injecting its hook when it is present. The test builder inserts that marker into `shaders/world0/gbuffers_terrain.fsh`. We need a fresh dump from the NoTerrainWash archive to confirm the final, post-Iris source actually contains or omits the call.

## Next diagnostic required

With `Photon_v1.4_Whitecap_NoTerrainWash_Test.zip` selected in Iris, launch the game, enter the world, then zip the new `whitecap-debug` directory and the same-run `logs/latest.log`.

Expected evidence:

- If terrain opt-out worked, `The_shader_pack_s_terrain.frag` should **not** contain the final `whitecap_wash(gbuffer_data_0);` call.
- Water fragment should still contain `whitecap_foam(fragment_color);`.
- `latest.log` should identify the exact NoTerrainWash ZIP as the selected shaderpack.

This one dump will determine whether the terrain isolation test was actually active. If the terrain wash is absent and the bands remain, stop modifying that path and isolate the water fragment foam next. If the terrain wash is still present, fix the marker insertion/targeting before interpreting the visual test.

## Why no further visual patch is published yet

The first output remap and the colour-shadow diagnostic did not remove the artifact. The latest NoTerrainWash result also reports no improvement, but its runtime source dump is missing. A further speculative shader edit would not be justified until we verify which hooks the tested archive actually disabled.

## Repository tools

- `patches/photon-v1.4-whitecap.patch` — water output mapping patch.
- `patches/photon-v1.4-whitecap-no-terrain-wash.patch` — terrain opt-out marker.
- `tools/apply_patch.py` — safe, hash-pinned water patch builder.
- `tools/build_no_terrain_wash_test.py` — diagnostic terrain opt-out build.
- `tools/build_no_shadow_color_test.py` — earlier colour-shadow test.
- `tools/check_debug_dump.py` — checks the water foam target.

Do not treat any diagnostic ZIP as a confirmed final fix until the relevant runtime dump and in-game result agree.
