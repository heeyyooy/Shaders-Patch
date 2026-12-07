# Photon v1.4 — Whitecap 2.4.2 compatibility fix

A focused compatibility patch for **Photon v1.4** with **Whitecap 2.4.2** on Iris.

## Bug

Whitecap's foreign-shader integration locates the fragment colour output by selecting the vec4 output at GLSL location 0. In Photon v1.4's water pass (shaders/program/gbuffers_all_translucent.fsh), location 0 is refraction_data, while the rendered water colour is fragment_color at location 1.

That makes Whitecap's whitecap_foam(...) injection modify the refraction payload instead of the water colour. The same payload is later consumed by Photon's refraction path, accounting for the malformed shoreline bands and missing water foam.

## Fix

Swap the two water-pass output locations and reverse the RENDERTARGETS order:

| GLSL output | Before | After |
|---|---:|---:|
| fragment_color | location 1 → colortex13 | location 0 → colortex13 |
| refraction_data | location 0 → colortex3 | location 1 → colortex3 |

The attachment mapping is preserved: water colour still goes to colortex13 and refraction data still goes to colortex3. Only the GLSL output-location ordering changes, so Whitecap's location-0 detection now targets the actual colour.

The patch does not change Photon lighting, wave displacement, shadow settings, or Whitecap configuration.

## Apply

The patcher is pinned to the clean official Photon v1.4 archive by SHA-1:

96c7730f5891a42e39bbf1f0f5a98fa99628a7fe

Run:

```bash
python tools/apply_patch.py Photon_v1.4.zip Photon_v1.4_Whitecap_Fix.zip
```

Then select Photon_v1.4_Whitecap_Fix.zip as the shader pack in Iris. Keep the original ZIP as a rollback copy.

The patcher refuses other Photon versions, already-patched archives, and unexpected shader contents instead of guessing or modifying unrelated files.

## Files

- patches/photon-v1.4-whitecap.patch — minimal unified diff.
- tools/apply_patch.py — reproducible ZIP patcher with input hash and output verification.
- tests/test_patch.py — structural regression test for the output and attachment mapping.

## Verification status

Static verification confirms that the new location 0 is fragment_color, the output Whitecap's patcher selects, and that both original render-target attachments retain their original meanings. An in-game visual check is still required with the exact Iris/Photon/Whitecap runtime.
