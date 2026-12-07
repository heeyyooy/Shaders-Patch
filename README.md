# Photon v1.4 × Whitecap 2.4.2 compatibility candidate — v6

**Target setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy present.

The v6 candidate addresses two issues observed in the user's runtime:
- colored shoreline bands caused by Whitecap modifying Photon's packed terrain G-buffer;
- faceted water shading caused by Photon's flat-interpolated TBN frame discarding Whitecap's per-vertex water tilt.

It also removes the compile error introduced by v5.

## Why v5 failed to compile

The v5 host shader inserted a direct call to `whitecap_wash(base_color)` inside Photon's shared solid fragment source. Whitecap only injects the `whitecap_wash()` implementation into shader programs that its Iris terrain hook recognizes. Some generated Sodium/Iris variants, including `terrain_cutout.fsh`, compile the Photon source without that Whitecap helper. They therefore failed with:

```
terrain_cutout.fsh: error C1503: undefined variable "whitecap_wash"
```

The v6 builder contains **no direct call** to `whitecap_wash()` and no conditional macro/no-op workaround. Whitecap itself selects and modifies a dedicated ordinary colour output in the program it supports. Unpatched terrain variants simply write the unwashed albedo to the same target, without referring to Whitecap symbols.

## v6 terrain adapter: separate colour output, intact packed G-buffer

Photon v1.4's `gbuffer_data_0` is a packed data output carrying albedo, material ID, flat normal and light levels. The original Whitecap hook modified this output as though it were ordinary RGBA, corrupting those packed channels and causing magenta/green shoreline bands.

The v6 solid shader declares three outputs:

```glsl
layout(location = 0) out vec4 whitecap_ground_color;
layout(location = 1) out vec4 gbuffer_data_0;
layout(location = 2) out vec4 gbuffer_data_1;

/* RENDERTARGETS: 17,1 */
```

For normal/specular mapping, the target list is `17,1,2`.

The solid shader writes:

```glsl
whitecap_ground_color = vec4(base_color.rgb, 1.0);
```

Whitecap 2.4.2 selects the location-0 `vec4` and appends its normal `whitecap_wash(whitecap_ground_color)` call after the host fragment main. The packed Photon G-buffer remains on `colortex1` with its original payload; the detailed normal/specular data remains on `colortex2`.

A separate `colortex17` is declared as `RGBA16F`, cleared to zero every frame. Alpha marks pixels where the solid pass wrote a valid ordinary albedo sample. Voxy's existing `colortex16` is not changed.

In `d4_deferred_shading.fsh`, Photon continues unpacking the material ID, normal and light levels from `colortex1`. For non-LOD pixels with a valid `colortex17` sample, deferred shading substitutes that ordinary albedo RGB. This lets wetness/foam colour influence the final terrain albedo without touching packed material, normal or light values.

## v6 water changes

The water fragment output is remapped so Whitecap's foam routine targets visible water colour, not Photon's refraction data:

| Output | GLSL location | Render target |
|---|---:|---:|
| water colour | 0 | `colortex13` |
| refraction data | 1 | `colortex3` |

Whitecap's per-vertex water normal and tangent are passed as smooth varyings for shading. Photon's original flat face frame remains available for water projection and top/side classification.

This improves interpolation of shading normals, but it does **not** create more water polygons. Actual mesh subdivision / tessellation is not implemented in v6.

## Build from the clean official Photon v1.4 archive

The builder only accepts the official unmodified ZIP with SHA-1:

`96c7730f5891a42e39bbf1f0f5a98fa99628a7fe`

Run from the repository root:

```bash
python tools/build_compatibility_fix.py Photon_v1.4.zip Photon_v1.4_Whitecap_Compatibility_Fix_v6.zip
```

It verifies the input hash, exact source anchors, the five changed files and ZIP CRC.

The v6 builder changes exactly:
- `shaders/include/buffers.glsl`
- `shaders/program/d4_deferred_shading.fsh`
- `shaders/program/gbuffers_all_solid.fsh`
- `shaders/program/gbuffers_all_translucent.fsh`
- `shaders/program/gbuffers_all_translucent.vsh`

It does not change Photon settings, shadow settings, Voxy's `colortex16`, or any other shader files.

## Runtime verification

Add this JVM argument to the Minecraft profile:

```
-Dwhitecap.dumpForeign=whitecap-debug
```

Select `Photon_v1.4_Whitecap_Compatibility_Fix_v6.zip`, launch Minecraft, enter the world, then zip the new `whitecap-debug` directory together with the same launch's `logs/latest.log`.

Check with:

```bash
python tools/check_compatibility_dump.py whitecap-debug.zip
```

Expected:
- selected pack is the v6 archive;
- terrain location-0 output is `whitecap_ground_color`;
- the Whitecap terrain wash target is `whitecap_ground_color`, not `gbuffer_data_0`;
- Whitecap reports the beach wash active;
- water foam target is `fragment_color`;
- smooth water normal/tangent varyings are present.

Then check in-game:
1. the coloured shoreline bands are gone;
2. wet sand and the incoming beach wash are visible again;
3. water shading looks smoother and no GLSL compile errors appear.

**Verification status:** v6 was built from the verified official Photon v1.4 archive and passed static ZIP checks. The GLSL compiler and actual visual result still require testing in the user's Minecraft/Iris runtime. Do not describe the candidate as a confirmed final fix until that test succeeds.

## Repository files

- `tools/build_compatibility_fix.py` — v6 builder.
- `tools/check_compatibility_dump.py` — v6 runtime dump verifier.
- `patches/photon-v1.4-whitecap-compatibility-v6.patch` — v6 shader diff.
- `tests/test_compatibility.py` — v6 adapter regression tests.
- `patches/photon-v1.4-whitecap-compatibility.patch` and the earlier NoTerrainWash / NoShadowColor files — previous experiments retained for audit only.
