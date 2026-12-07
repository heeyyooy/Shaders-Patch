# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Target setup reported:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13. Voxy is also present.

## What the two runtime dumps establish

### Original dump

The first supplied dump had:

```glsl
layout(location = 0) out vec4 refraction_data;
layout(location = 1) out vec4 fragment_color;
// ...
whitecap_foam(refraction_data);
```

Photon's water shader writes packed normal/refraction information into `refraction_data.xy/zw`, so Whitecap was blending foam into the data buffer rather than the visible water colour.

### Patched dump

The newer supplied dump now has:

```glsl
layout(location = 0) out vec4 fragment_color;
layout(location = 1) out vec4 refraction_data;
// ...
whitecap_foam(fragment_color);
```

This confirms that the first output-remap patch changed the generated GLSL as intended. **The user reports that the shoreline bands remain**, so that remap alone is not a complete fix. Do not describe the first patch as a confirmed solution.

The newer debug archive did not include `latest.log`, so the selected shaderpack name could not be independently confirmed from the log. The changed fragment output and call target are, however, visible in the supplied shader dump.

## Next hypothesis: Photon coloured-shadow path

Photon v1.4 enables `SHADOW_COLOR` by default in `shaders/settings.glsl`. Its High and Ultra profiles also enable it in `shaders/shaders.properties`.

Photon has a reported shoreline artifact with third-party water waves when `SHADOW_COLOR` is enabled. In Photon issue [#380](https://github.com/sixthsurge/photon/issues/380), the reporter found that shoreline flicker with Physics Mod waves disappeared after turning `SHADOW_COLOR` off. A commenter suspected the coloured-shadow water texture sampling path in `shaders/program/shadow.fsh`, but did not establish the root cause conclusively.

That report is not the same setup: it involved Minecraft 1.21.8, Iris 1.9.1, Physics Mod and an AMD GPU. It is therefore a **testable hypothesis**, not proof that Whitecap on the user's NeoForge/Iris setup has the same bug.

## Diagnostic build

A separate test build keeps the Whitecap output remap and forcibly disables:

- `SHADOW_COLOR`
- `AIR_FOG_COLORED_LIGHT_SHAFTS`

The second option is also disabled to avoid a separate Photon compile failure reported in issue #380 when coloured light shafts remain enabled while coloured shadows are off.

Build from the clean official Photon v1.4 archive:

```bash
python tools/build_no_shadow_color_test.py Photon_v1.4.zip Photon_v1.4_Whitecap_NoShadowColor_Test.zip
```

This build is diagnostic only. It also removes Photon coloured shadows and coloured light shafts, so those two visual features will be unavailable during the test.

## Interpretation

- **Bands disappear:** strong evidence that the remaining artifact is in or triggered by Photon’s coloured-shadow path. The next patch should isolate/adjust that path rather than changing the Whitecap foam output again.
- **Bands remain:** coloured shadows are not sufficient to explain the artifact; continue by isolating Whitecap foam texture sampling, foam varyings, and the water vertex/shadow pass.

## Existing patch

The first output-remap patch and its safe version-pinned builder remain available:

- `patches/photon-v1.4-whitecap.patch`
- `tools/apply_patch.py`

The diagnostic build is created separately by:

- `tools/build_no_shadow_color_test.py`

A source dump can be checked using:

```bash
python tools/check_debug_dump.py whitecap-debug.zip
```

Static GLSL checks do not replace the in-game test.
