# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Reported setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy.

## Runtime results so far

### Water output remap

The original runtime dump showed Whitecap injecting `whitecap_foam(refraction_data)`, while Photon stores encoded water-normal/refraction information in `refraction_data`. The output remap changes the declarations and `RENDERTARGETS` so Whitecap calls `whitecap_foam(fragment_color)`. A later dump confirmed that change, but the shoreline artifact remained. This remap alone is not the complete fix.

### Why the first two terrain opt-out tests did not work

The v1 test put `/* whitecap:foreign */` in the `world0/gbuffers_terrain.fsh` wrapper. The v2 test moved it into `program/gbuffers_all_solid.fsh`. Neither attempt suppressed the hook. The runtime dump and Whitecap status line prove that `ForeignPatch.fragment()` still accepted the terrain fragment source and inserted `whitecap_wash(gbuffer_data_0)`. The precise reason the marker did not reach or match the source string checked by Whitecap is not established yet; do not assume that comments are always stripped.

The latest v2 dump (provided by the user) confirms:
- Iris really did load `Photon_v1.4_Whitecap_NoTerrainWash_Test_v2.zip`.
- `whitecap_wash(gbuffer_data_0)` was still inserted.
- Whitecap still logged that the beaches carry the wash.

Therefore those earlier tests did not disable the terrain hook and cannot be used to rule out the terrain path.

### Whitecap 2.4.2 matcher, confirmed from its class bytecode

The supplied Whitecap JAR contains `ForeignPatch.colorOutput()`. Its first regular expression (`OUT0`) matches:

```regex
layout\s*\(\s*location\s*=\s*0\s*\)\s*out\s+(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+(\w+)\s*;
```

If that does not match, it falls back to:

```regex
(?m)^\s*out\s+(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+(\w+)\s*;
```

Photon's `gbuffer_data_0` is a packed output, not a regular RGBA colour:

```glsl
gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);
gbuffer_data_0.y = pack_unorm_2x8(base_color.b, material_mask);
gbuffer_data_0.z = pack_unorm_2x8(encode_unit_vector(tbn[2]));
gbuffer_data_0.w = pack_unorm_2x8(adjusted_light_levels);
```

Whitecap's wash routine treats the selected output as ordinary RGB and modifies it. The G-buffer path is a concrete compatibility concern, but still needs to be isolated correctly in-game.

## Diagnostic build v3

The previous comment-marker approach is replaced with an output-declaration form that is semantically equivalent for OpenGL fragment output routing but does not match either Whitecap colour-output regex:

```glsl
layout(location = 0, index = 0) out vec4 gbuffer_data_0;
```

The fragment output remains at `location = 0`, `index = 0`, and remains a `vec4`; the change only makes the declaration invisible to Whitecap's overly narrow colour-output matcher. If Iris preserves this layout qualifier in the transformed source, `ForeignPatch.colorOutput()` returns null, `groundFragment()` returns null, and `IrisWaves.ground()` returns the original shader source map without adding the wash hook.

The builder changes only two Photon files from the clean official v1.4 archive:

1. `shaders/program/gbuffers_all_translucent.fsh` — route Whitecap water foam to `fragment_color` and preserve the original attachments.
2. `shaders/program/gbuffers_all_solid.fsh` — add explicit `index = 0` to the packed terrain output so Whitecap does not mistake it for a normal colour output.

No marker comment or shadow-setting changes are used. Water displacement and water foam source remain enabled. The diagnostic trade-off is that Whitecap will refuse its terrain wash integration; this test is solely to isolate the colored shoreline artifact.

Build from the clean official Photon v1.4 archive:

```bash
python tools/build_no_terrain_wash_test.py Photon_v1.4.zip Photon_v1.4_Whitecap_NoTerrainWash_Test_v3.zip
```

The builder is pinned to official Photon v1.4 SHA-1:

`96c7730f5891a42e39bbf1f0f5a98fa99628a7fe`

The user should test `Photon_v1.4_Whitecap_NoTerrainWash_Test_v3.zip` and send a fresh `whitecap-debug` directory together with `logs/latest.log`.

### Expected successful opt-out in the next runtime dump

- The transformed terrain fragment declaration should still show `layout(location = 0, index = 0) out vec4 gbuffer_data_0;`.
- The terrain shader must **not** contain the final call `whitecap_wash(gbuffer_data_0);`.
- Whitecap log should say: `The shader pack's terrain is not shaped the way this Whitecap knows: no wash on its beaches.`
- Water fragment should still contain `whitecap_foam(fragment_color);`.

If the declaration loses `index = 0` during Iris transformation, Whitecap may still find the output and inject the wash. In that case the diagnostic should be revised; do not conclude anything about the cause of the bands from an inactive test.

## Verification script

After collecting a fresh runtime dump:

```bash
python tools/check_debug_hooks.py whitecap-debug.zip
```

It checks the selected shaderpack, transformed terrain declaration, final wash call, Whitecap status line, and water foam output target.

## Repository files

- `patches/photon-v1.4-whitecap.patch` — water output mapping patch.
- `patches/photon-v1.4-whitecap-no-terrain-wash.patch` — updated no-terrain-wash diff (v3 output qualifier strategy).
- `tools/apply_patch.py` — safe water patch builder.
- `tools/build_no_terrain_wash_test.py` — v3 terrain isolation builder.
- `tools/build_no_shadow_color_test.py` — earlier colour-shadow diagnostic.
- `tools/check_debug_dump.py` — water foam target check.
- `tools/check_debug_hooks.py` — terrain opt-out and water hook runtime verification.
- `tests/test_patch.py` — structural tests, including Whitecap's output matcher.

A diagnostic is not a final fix until the generated runtime source and in-game result are both verified.
