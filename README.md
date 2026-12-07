# Photon v1.4 × Whitecap 2.4.2 compatibility patch

A targeted compatibility patch for **Photon v1.4** with **Whitecap 2.4.2** on Iris.

## Confirmed from the user's runtime dump

The supplied diagnostic ZIP was captured while the **original** `photon_v1.4.zip` was selected (see `latest.log`: `Using shaderpack: photon_v1.4.zip`).

In the dumped water fragment shader:

- `layout(location = 0) out vec4 refraction_data;`
- `layout(location = 1) out vec4 fragment_color;`
- At the end, Whitecap injects `whitecap_foam(refraction_data);`

Photon writes the packed water-normal data into `refraction_data.xy/zw` in its host fragment main. Whitecap then applies its foam blend to that same vec4. This means the foam routine modifies the refraction payload instead of the visible water colour. It is consistent with the shoreline colour bands in the supplied screenshot.

Relevant Whitecap 2.4.2 behaviour: its foreign-shader patcher selects the vec4 fragment output declared at GLSL location 0 and injects `whitecap_foam(OUT)` after the host fragment main.

## Patch

The patch changes only the water variant of `shaders/program/gbuffers_all_translucent.fsh`:

| Output | Original | Patched |
|---|---|---|
| `fragment_color` | location 1 → `colortex13` | location 0 → `colortex13` |
| `refraction_data` | location 0 → `colortex3` | location 1 → `colortex3` |

The `RENDERTARGETS` order is changed from `3,13` to `13,3` so both outputs continue writing to their original render targets.

With the patch active, Whitecap's generated water fragment shader must contain:

```glsl
layout(location = 0) out vec4 fragment_color;
layout(location = 1) out vec4 refraction_data;
/* RENDERTARGETS: 13,3 */

// At the end of main():
whitecap_foam(fragment_color);
```

This expected generated source has **not yet been verified from a patched runtime dump**. The first user test reported no visible improvement, so the patch must not be called confirmed working until the generated dump shows the expected call and the in-game shoreline is checked again.

## Use

The patcher is pinned to the clean official Photon v1.4 archive by SHA-1:

`96c7730f5891a42e39bbf1f0f5a98fa99628a7fe`

Run from the repository root:

```bash
python tools/apply_patch.py Photon_v1.4.zip Photon_v1.4_Whitecap_Fix.zip
```

Select `Photon_v1.4_Whitecap_Fix.zip` in Iris. Keep the original ZIP as a rollback copy.

The patcher refuses other Photon versions, already-patched archives, and unexpected shader contents.

## Runtime verification

Enable Whitecap's shader source dump with this JVM argument:

```
-Dwhitecap.dumpForeign=whitecap-debug
```

Launch the game with the patched pack selected and enter the world. The log must show the patched ZIP name, not `photon_v1.4.zip`.

Zip the `whitecap-debug` directory together with `logs/latest.log`, then run:

```bash
python tools/check_debug_dump.py whitecap-debug.zip
```

The checker passes only when Whitecap targets `fragment_color` and location 0 is `fragment_color`.

## Files

- `patches/photon-v1.4-whitecap.patch` — minimal unified diff.
- `tools/apply_patch.py` — safe and version-pinned ZIP patcher.
- `tools/check_debug_dump.py` — checks the live Whitecap dump and selected shaderpack.
- `tests/test_patch.py` — structural tests for output and render-target mapping.

Static source checks are not a substitute for in-game verification.
