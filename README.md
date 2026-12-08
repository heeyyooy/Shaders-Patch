# Photon v1.4 — Whitecap and Voxy compatibility

The `photon_v1.4.zip` file in this branch is the **complete shader pack**. The water and shadow changes are built directly into that ZIP; there is no separate patch archive to apply.

## Included changes

- Whitecap 2.4.2 water compatibility, including a stable face-TBN for water projection/classification while retaining smooth Whitecap normals for shading and reflections.
- Voxy-safe render targets: Voxy water remains in `colortex16`; Photon normal/specular data remains in `colortex2`.
- Stable Voxy shadow-boundary fade. Photon now anchors the Bayer pattern to absolute world coordinates instead of `gl_FragCoord` in the shadow map. This retains Voxy's configured fade range while avoiding a pattern that slides over terrain as the shadow projection moves.

## Files

- `photon_v1.4.zip` — ready-to-use full shader pack.
- `photon_v1.4-original.zip` — untouched original archive retained as a rollback source.

## Rebuild

From the repository root:

```bash
python tools/build_photon_v1_4_ready.py photon_v1.4-original.zip photon_v1.4.zip
```

The build script verifies the original Photon v1.4 SHA-1, builds the Whitecap/VOXY render-target compatibility base, applies the water face-TBN change, patches the shadow shaders, then verifies ZIP integrity and the exact set of modified shader files.

## Validation

Automated tests cover the render-target layout, Whitecap water TBN, Voxy depth guard, and world-anchored shadow fade. ZIP CRC and changed-file checks run during the build.

The build has not been validated by live Iris shader compilation or in-game rendering. Treat the updated ZIP as a test candidate until the shadows and water are checked in Minecraft.
