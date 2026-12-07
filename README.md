# Photon v1.4 × Whitecap 2.4.2 compatibility candidate — v6

**Target setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13. Voxy is supported by a separate conditional path.

## v5 compile failure and correction

The v5 candidate inserted a direct call to `whitecap_wash(base_color)` into Photon's shared solid fragment source. Not every shader variant receives Whitecap's helper function, so variants such as `terrain_cutout.fsh` failed with:

```
error C1503: undefined variable "whitecap_wash"
```

The v6 candidate removes every direct `whitecap_wash()` call from Photon host GLSL. Instead, it exposes a dedicated ordinary colour output at fragment location 0. Whitecap's own Iris integration detects that output and adds its wash helper/call only to the terrain shader program it supports. Other Photon solid variants no longer reference an undefined Whitecap symbol.

## Why the dedicated output is needed

Photon v1.4's original `gbuffer_data_0` is a packed data output carrying albedo, material ID, flat normal and light levels. The original Whitecap hook modified this packed output as if it were a regular RGBA colour, corrupting those channels and producing magenta/green shoreline bands.

The v6 solid program now exposes:

```glsl
layout(location = 0) out vec4 whitecap_ground_color;
layout(location = 1) out vec4 gbuffer_data_0;
layout(location = 2) out vec4 gbuffer_data_1;
```

The colour output receives the plain, un-packed albedo:

```glsl
whitecap_ground_color = vec4(base_color.rgb, 1.0);
```

Whitecap washes this independent colour output. Photon keeps its packed material ID, normals and lighting data in the original G-buffer attachment(s). The deferred shading pass then substitutes the washed RGB into the final albedo where the ordinary solid colour target has a valid alpha marker. This preserves the beach wetness/wash without letting Whitecap modify Photon’s packed G-buffer.

## Render-target allocation and LOD compatibility

No `colortex17` is used. The output target is selected according to the active LOD integration:

| Runtime path | Whitecap albedo target | Treatment of other data |
|---|---|---|
| No LOD mod active (including the current base test profile) | Existing `colortex15`, changed from the LOD-only R32F allocation to cleared RGBA16F | No LOD depth data is needed |
| Voxy active | Existing `colortex16` | Voxy's distant-water G-buffer is redirected from `colortex16` to `colortex2`; Voxy's blend shader reads it there |
| Distant Horizons active without Voxy | No Whitecap terrain wash in this candidate | `colortex15` remains reserved for combined LOD depth; the packed output is marked with `index = 0` so Whitecap's ordinary colour-output matcher does not select it |

The Voxy path uses the existing Voxy target rather than allocating another colour buffer. Its distant-water G-buffer is moved to `colortex2`, which is only consumed for LOD water pixels by the relevant deferred/blend logic; normal/specular reads from the vanilla G-buffer are guarded to non-LOD pixels. This path still requires validation in a runtime with Voxy enabled.

The current debug log supplied by the user did not show Voxy or Distant Horizons, so the no-LOD `colortex15` branch is the one expected to run in that base test profile.

## Water changes

The water fragment outputs are remapped so Whitecap's foam routine targets visible water colour, not Photon's refraction data:

| Output | GLSL location | Render target |
|---|---:|---:|
| water colour | 0 | `colortex13` |
| refraction data | 1 | `colortex3` |

Whitecap's per-vertex water normal and tangent are passed as smooth varyings for shading. Photon's original flat face frame remains for water projection and top/side classification. This is intended to smooth the faceted lighting caused by flat interpolation of Whitecap's per-vertex tilt.

**This does not add water polygons or perform tessellation.** If the water surface silhouette still looks like large flat quads after v6, that needs a separate geometry-density solution. Whitecap 2.4.2 changes its foam varying path when geometry/tessellation stages are present, so adding a new stage requires coordinated Whitecap support.

## Build from the clean official Photon v1.4 ZIP

The builder only accepts the official unmodified Photon v1.4 archive by SHA-1:

`96c7730f5891a42e39bbf1f0f5a98fa99628a7fe`

Run from the repository root:

```bash
python tools/build_compatibility_fix.py Photon_v1.4.zip Photon_v1.4_Whitecap_Compatibility_Fix_v6.zip
```

The builder verifies the input hash, exact source anchors, the expected changed-file set and ZIP CRC. It changes exactly seven files:

- `shaders/include/buffers.glsl`
- `shaders/program/d4_deferred_shading.fsh`
- `shaders/program/gbuffers_all_solid.fsh`
- `shaders/program/c1_blend_layers.fsh`
- `shaders/program/voxy.json`
- `shaders/program/gbuffers_all_translucent.fsh`
- `shaders/program/gbuffers_all_translucent.vsh`

It does not add `colortex17`, does not make direct Whitecap helper calls from Photon host code, and does not change Photon shadow settings.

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
- Whitecap washes `whitecap_ground_color`, not `gbuffer_data_0`;
- Whitecap reports the beach wash active;
- water foam targets `fragment_color`;
- smooth water normal/tangent varyings are present.

Then verify in-game:
1. the coloured shoreline bands are gone;
2. wet sand and the incoming beach wash are visible again;
3. no `undefined variable "whitecap_wash"` compile error appears;
4. water shading looks smoother.

**Verification status:** v6 was built from the hash-verified official Photon v1.4 archive. ZIP CRC and structural checks passed; GitHub Actions regression tests passed. The Iris shader compiler and visual result still require testing in the user's Minecraft instance. The Voxy-specific buffer remap also requires a test with Voxy actually loaded.

## Repository tools

- `tools/build_compatibility_fix.py` — v6 version-pinned builder.
- `tools/check_compatibility_dump.py` — v6 runtime dump verifier.
- `tests/test_compatibility.py` — structural regression tests.
- `patches/photon-v1.4-whitecap-compatibility-v6.patch` — v6 shader diff.
- Earlier NoTerrainWash and NoShadowColor files are diagnostic experiments, not final fixes.
