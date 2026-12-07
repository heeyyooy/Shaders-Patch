# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Reported setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy.

## Runtime result: NoTerrainWash test v1

The user provided `whitecap-debug(2).zip`, and its `latest.log` confirms that Iris selected:

```
Photon_v1.4_Whitecap_NoTerrainWash_Test.zip
```

However, the generated terrain fragment shader still contained:

```glsl
whitecap_wash(gbuffer_data_0);
```

The log also said:

```
[Whitecap] The shader pack's beaches carry the wash.
```

Therefore the first NoTerrainWash test had **not disabled** Whitecap's terrain wash. Its marker had been inserted into `shaders/world0/gbuffers_terrain.fsh`, which is only a wrapper around the actual program source. The Whitecap Iris hook receives the shared program source with `main()`, and its `ForeignPatch.fragment()` checks that exact source string for the marker before inserting the wash.

## Corrected diagnostic build v2

The marker must be placed in:

`shaders/program/gbuffers_all_solid.fsh`

This is the actual shared fragment program that declares `gbuffer_data_0` and contains the host `main()` that Whitecap patches. Whitecap's bytecode confirms:

- `IrisWaves.ground()` passes the program fragment source to `ForeignGlsl.groundFragment()`.
- `ForeignGlsl.groundFragment()` calls `ForeignPatch.fragment()`.
- `ForeignPatch.fragment()` returns `null` immediately when its input contains `/* whitecap:foreign */`.
- `IrisWaves.ground()` returns the unmodified program map if either the ground vertex or fragment patch is null.

So a marker in the actual `gbuffers_all_solid.fsh` should prevent both terrain vertex and fragment wash integration for the terrain program.

A new diagnostic archive is built from the official Photon v1.4 ZIP and contains:

1. The existing water output remap, keeping Whitecap foam away from Photon's refraction payload.
2. The opt-out marker in `shaders/program/gbuffers_all_solid.fsh`, before its output declarations and `main()`.

Water vertex displacement and water foam remain enabled. Photon shadow settings are unchanged. Only the terrain/beach wash integration is intentionally skipped.

Build:

```bash
python tools/build_no_terrain_wash_test.py Photon_v1.4.zip Photon_v1.4_Whitecap_NoTerrainWash_Test_v2.zip
```

The user should then provide a fresh dump from that exact ZIP. Expected runtime evidence:

- `latest.log` says `Using shaderpack: Photon_v1.4_Whitecap_NoTerrainWash_Test_v2.zip`.
- Whitecap log says the shader pack's terrain is not shaped the way Whitecap expects / no wash on its beaches.
- `The_shader_pack_s_terrain.frag` does **not** contain the final `whitecap_wash(gbuffer_data_0);` call.
- `The_shader_pack_s_water.frag` still contains `whitecap_foam(fragment_color);`.

If these conditions hold and bands remain, then the terrain wash is not the source of the bands; next isolate the water foam shader path and the water vertex displacement path separately.

## Water output remap

The original water dump showed Whitecap injecting `whitecap_foam(refraction_data)`, while Photon uses that output to carry encoded water-normal/refraction information. The water output remap changes this to `whitecap_foam(fragment_color)`. A later dump confirmed that generated GLSL change, but the user reported that the shoreline bands remained. This remap alone is not the complete fix.

## Packed terrain G-buffer

Photon v1.4's `gbuffer_data_0` is a packed data output, not a regular RGBA colour buffer:

```glsl
gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);
gbuffer_data_0.y = pack_unorm_2x8(base_color.b, material_mask);
gbuffer_data_0.z = pack_unorm_2x8(encode_unit_vector(tbn[2]));
gbuffer_data_0.w = pack_unorm_2x8(adjusted_light_levels);
```

Whitecap's wash routine treats the supplied vec4 as an ordinary colour and modifies `c.rgb`. This remains a credible compatibility flaw, but the earlier terrain test did not actually disable it.

## Previous colour-shadow test

The NoShadowColor diagnostic did not remove the bands, as reported by the user. It is not the preferred next test.

## Repository tools

- `patches/photon-v1.4-whitecap.patch` — water output mapping patch.
- `patches/photon-v1.4-whitecap-no-terrain-wash.patch` — corrected terrain opt-out diff.
- `tools/apply_patch.py` — safe, hash-pinned water patch builder.
- `tools/build_no_terrain_wash_test.py` — corrected diagnostic terrain opt-out builder.
- `tools/build_no_shadow_color_test.py` — earlier colour-shadow test.
- `tools/check_debug_dump.py` — checks the water foam target.
- `tools/check_debug_hooks.py` — checks the terrain and water hooks in a runtime dump.

Do not treat any diagnostic ZIP as a confirmed final fix until the relevant runtime dump and in-game result agree.
