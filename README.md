# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Reported runtime:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13. Voxy is also present.

## Confirmed findings from the user's shader dumps and Photon source

### 1. Water fragment output

The original runtime dump showed Whitecap injecting:

```glsl
layout(location = 0) out vec4 refraction_data;
layout(location = 1) out vec4 fragment_color;
// ...
whitecap_foam(refraction_data);
```

Photon's water shader stores packed water-normal/refraction information in `refraction_data.xy/zw`. Whitecap was blending foam into that payload, not the visible water colour.

The first water output remap changes the declarations and `RENDERTARGETS` mapping so Whitecap calls `whitecap_foam(fragment_color)`. The user's subsequent shader dump confirms that this change reached the generated shader. However, the user reports that the shoreline bands remained. The output remap is necessary to avoid corrupting the water refraction payload, but it is **not the complete shoreline fix**.

### 2. Terrain G-buffer output — second confirmed mismatch

The supplied `The_shader_pack_s_terrain.frag` shows Whitecap injecting:

```glsl
void main() {
    whitecap_hostMain();
    whitecap_wash(gbuffer_data_0);
}
```

Photon v1.4's `shaders/program/gbuffers_all_solid.fsh` declares `gbuffer_data_0` as its location-0 output and explicitly documents it as packed data:

```glsl
layout(location = 0) out vec4 gbuffer_data_0; // albedo, block ID, flat normal, light levels
```

It packs albedo, material ID, normals, and light levels into the four channels (using `pack_unorm_2x8`). This is **not a normal RGBA colour buffer**. Yet Whitecap's generic terrain wash function treats the output argument as ordinary RGB and modifies `c.rgb`. That means the injected wash can overwrite packed material, normal, and light data. The resulting corrupted G-buffer is consistent with the magenta/green bands visible on the sand.

This explains why the earlier water-output remap and the `SHADOW_COLOR` diagnostic did not remove the shoreline bands.

## Current diagnostic build

`Photon_v1.4_Whitecap_NoTerrainWash_Test.zip` makes two isolated changes from a clean official Photon v1.4 archive:

1. Keeps the water output remap, so water foam targets `fragment_color` and the refraction payload remains in `colortex3`.
2. Adds Whitecap's documented opt-out marker `/* whitecap:foreign */` only to `shaders/world0/gbuffers_terrain.fsh`. Whitecap then skips its generic terrain fragment wash for Overworld terrain, avoiding writes into Photon’s packed `gbuffer_data_0`.

It does **not** disable Photon shadows or alter the water vertex patch. Water waves and Whitecap foam on the water remain enabled. The trade-off is that the wash/foam painted over the sand is temporarily disabled in the Overworld. This ZIP is a diagnostic isolation build, not yet a full implementation of packed-G-buffer-aware terrain wash.

Build from the clean official Photon v1.4 ZIP:

```bash
python tools/build_no_terrain_wash_test.py Photon_v1.4.zip Photon_v1.4_Whitecap_NoTerrainWash_Test.zip
```

The builder refuses unrecognized Photon archives and verifies the output ZIP.

## Test interpretation

- **Bands disappear:** confirms the terrain wash injection into Photon’s packed G-buffer was responsible. A complete fix would need a Photon-aware wash function that decodes the packed albedo, applies the wash to albedo only, then repacks material ID, normal and light values unchanged.
- **Bands remain:** the terrain wash is not the only source; next isolate the water vertex displacement and water refraction paths separately.

## Previous colour-shadow test

The NoShadowColor diagnostic did not remove the bands, as reported by the user. It is not the preferred next test.

## Files

- `patches/photon-v1.4-whitecap.patch` — water output mapping patch.
- `tools/apply_patch.py` — safe, hash-pinned original patch builder.
- `tools/check_debug_dump.py` — verifies the actual Whitecap water foam output target.
- `tools/build_no_terrain_wash_test.py` — builds the terrain-wash isolation test.
- `tools/build_no_shadow_color_test.py` — earlier colour-shadow diagnostic.
- `tests/test_patch.py` — initial structural tests.

Static source inspection identifies a concrete invalid G-buffer write, but the latest diagnostic still needs an in-game result.
