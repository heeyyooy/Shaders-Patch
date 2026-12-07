# Photon v1.4 × Whitecap 2.4.2 compatibility candidate

**Target runtime:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy present.

This repository contains a focused compatibility candidate based on the user's actual shader dumps and the Photon v1.4 / Whitecap 2.4.2 sources. It is not yet a confirmed in-game fix: the final candidate must still be compiled and visually tested in the user's Minecraft instance.

## Runtime evidence that motivated this patch

The user's original Whitecap dump showed the water foam routine targeting `refraction_data`. Photon uses that attachment to store packed water-normal data. The water output mapping below moves the visible water colour to location 0 while preserving the original render-target semantics.

The terrain dump showed Whitecap appending `whitecap_wash(gbuffer_data_0)`. Photon packs four unrelated data channels into that vec4: albedo, material ID, flat normal, and light levels. Applying the beach wash to that packed output corrupts the G-buffer. The user's v3 test bypassed the terrain hook and made the colored shoreline bands disappear, but it also removed the wet-sand effect. That isolated the cause.

The user's v3 and v4 water shader dumps also showed that Whitecap tilts normals/tangents per vertex, while Photon declared the water TBN matrix as `flat`. This discarded per-vertex variation at fragment shading and made the waves look faceted. The water shader source itself was unchanged between the terrain opt-out tests.

## What Compatibility Fix v5 changes

The builder accepts only the clean official Photon v1.4 ZIP by SHA-1:

`96c7730f5891a42e39bbf1f0f5a98fa99628a7fe`

It changes six GLSL files:

1. `shaders/program/gbuffers_all_solid.fsh`: Whitecap's beach wash is called on the ordinary `base_color` immediately before Photon packs the G-buffer. After the original host main, a function-like macro converts Whitecap's automatically appended `whitecap_wash(gbuffer_data_0)` call to a no-op. The first call therefore washes normal albedo; the second does not corrupt packed data.
2. `shaders/world0/gbuffers_terrain.fsh`, `world1/gbuffers_terrain.fsh`, and `world-1/gbuffers_terrain.fsh`: define `PHOTON_WHITECAP_GROUND` only for the corresponding terrain programs, so the pre-pack wash is not applied to unrelated programs using the shared solid shader.
3. `shaders/program/gbuffers_all_translucent.fsh` and `gbuffers_all_translucent.vsh`: pass Whitecap's per-vertex water normal and tangent as smooth varyings. The fragment shader re-orthonormalizes that frame for lighting and normal transforms, while retaining Photon's original flat face frame for water UV projection and top/side classification.

The water fragment output remap is:

| GLSL output | Original | Candidate |
|---|---|---|
| water colour | location 1 → `colortex13` | location 0 → `colortex13` |
| refraction data | location 0 → `colortex3` | location 1 → `colortex3` |

No additional render targets are allocated. The existing Voxy/LoD-related buffers are untouched.

## What this does not do

The smooth water-normal/tangent path improves interpolation of the displaced surface's shading. It does **not** create extra geometry or increase the number of water polygons. Whitecap 2.4.2's Iris integration drops its foam varyings when a geometry or tessellation stage is present, so adding a new subdivision stage without a matching Whitecap-stage implementation would risk disabling foam. If the water silhouette itself still looks like coarse quads after v5, a separate coordinated geometry-stage implementation will be needed.

## Build from GitHub

Download the clean official Photon v1.4 ZIP, place it in the repository root as `Photon_v1.4.zip`, then run:

```bash
python tools/build_compatibility_fix.py Photon_v1.4.zip Photon_v1.4_Whitecap_Compatibility_Fix_v5.zip
```

The script verifies the input SHA-1, requires exact shader anchors, checks that only the six expected files change, and validates the output ZIP CRC.

## Runtime verification

Add this JVM argument to the affected Minecraft profile:

```
-Dwhitecap.dumpForeign=whitecap-debug
```

Select `Photon_v1.4_Whitecap_Compatibility_Fix_v5.zip`, launch the game, enter the world, then zip the new `whitecap-debug` directory together with that same launch's `logs/latest.log`.

Check the dump with:

```bash
python tools/check_compatibility_dump.py whitecap-debug.zip
```

The checker verifies:
- Iris selected the v5 archive;
- Whitecap still considers the beaches washed;
- `whitecap_wash(base_color)` is before G-buffer packing;
- the no-op macro is positioned between host main and Whitecap's appended wrapper;
- water foam targets `fragment_color`;
- the new smooth water normal/tangent varyings are present.

The actual GLSL compiler result and visual result must still be checked in-game. If there is a compile error, send `latest.log` and the debug dump before making further changes.

## Files

- `patches/photon-v1.4-whitecap-compatibility.patch` — six-file unified diff.
- `tools/build_compatibility_fix.py` — version-pinned builder for v5.
- `tools/check_compatibility_dump.py` — runtime dump verifier.
- `tests/test_compatibility.py` — structural regression tests.
- `tools/apply_patch.py`, `tools/build_no_terrain_wash_test.py`, and `tools/build_no_shadow_color_test.py` — earlier isolated experiments, retained for audit only.

The earlier NoTerrainWash archives are diagnostic only. Use the v5 compatibility candidate for the next in-game test.
