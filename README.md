# Photon v1.4 — Whitecap and Voxy compatibility

The `photon_v1.4.zip` file in this branch is the **complete shader pack**. Whitecap water, terrain wet-sand mapping, and Voxy compatibility changes are built directly into that ZIP.

## Included changes

- Whitecap 2.4.2 water-output mapping so its foam/wave code modifies the visible water colour rather than Photon's refraction-data attachment.
- Stable water face-TBN for projection and top/side classification while retaining smooth Whitecap water normals for shading.
- Whitecap terrain-colour adapter for the wet-sand/wave wash in both no-LOD and Voxy modes.

## Voxy terrain colour and water G-buffer

Voxy's existing shader interface declares translucent draw buffers `[13, 16]`; `colortex16` is also sampled by Photon's `c1_blend_layers.fsh` for the distant-water G-buffer.

The compatibility build keeps those Voxy declarations and that water-G-buffer read unchanged. For the Whitecap terrain wash, the vanilla solid pass stores an alpha-zero terrain-colour marker in `colortex16`. In deferred shading this marker is accepted only when the pixel is not Voxy LOD terrain, Voxy translucent depth is clear, and the marker contains a nonzero colour. This is a shared-buffer arrangement, not a new render target; its behavior must still be checked in the exact Iris/Voxy runtime because static tests cannot verify pass ordering or texture flips.

## Voxy LOD shadows

The diagnostic build applies the one-line SSRT depth-coordinate workaround proposed in Photon PR [#462](https://github.com/sixthsurge/photon/pull/462) for the banding reported in Photon issue [#461](https://github.com/sixthsurge/photon/issues/461).

This workaround changes the screen-space ray origin used for the Voxy LOD depth texture. It can reduce or effectively suppress SSRT on distant Voxy terrain; it is not a complete replacement for correctly ray-traced LOD shadows. It does not change Photon's conventional shadow-map files `shadow.vsh` / `shadow.fsh`, and does not change the cloud-shadow implementation. Verify terrain, block, and cloud shadows separately in-game.

## Build and tests

From the repository root:

```bash
python tools/build_photon_v1_4_ready.py photon_v1.4-original.zip photon_v1.4.zip
python -m unittest discover -s tests -v
```

The build pins the clean Photon v1.4 source SHA-1, validates the exact changed shader-file set, preserves the original conventional shadow programs, and checks ZIP integrity. Automated tests are structural checks only; final appearance must be confirmed with Minecraft 1.21.1, NeoForge, Iris 1.8.14-beta.1, Sodium 0.8.13, Whitecap 2.4.2, and the selected Voxy build.
