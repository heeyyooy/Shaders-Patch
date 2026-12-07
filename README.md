# Photon v1.4 patch

A Whitecap compatibility patch for the official Photon v1.4 shader pack. It separates the stable water-face basis used for projection and classification from the smoothly interpolated Whitecap normal used for lighting.

## Output

`photon_v1.4-patch.zip`

## Build

The water-face patch is based on the confirmed v6 compatibility archive. Build that base first from the exact Photon source ZIP accepted by the v6 builder:

```bash
python tools/build_compatibility_fix.py photon_v1.4.zip Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip
```

Then build the named patch archive:

```bash
python tools/build_water_face_tbn_test.py Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip
```

The second command writes `photon_v1.4-patch.zip` in the current directory. An optional second argument can be supplied to choose a different output path.

The compatibility builder is pinned to the official Photon v1.4 source archive. Its Voxy path preserves Photon/Voxy's original `colortex16` water G-buffer and keeps `colortex2` for normal/specular data. It shares the terrain albedo target using an alpha-zero marker and skips that marker where Voxy translucent depth is present. The compatibility build changes five shader files; the follow-up water-face patch changes only:

- `shaders/program/gbuffers_all_translucent.fsh`

It preserves Whitecap `shaderPackShading`, Whitecap geometric water displacement, Photon `WATER_DISPLACEMENT`, and Photon `WATER_WAVES`. The patch uses a stable block-face TBN for water projection and classification while retaining smooth Whitecap normals for shading and reflections.

## Validation status

- The v6 beach/sand compatibility result was confirmed by the user.
- The v9 water-face patch passes its structural regression tests and ZIP CRC / one-file-only checks.
- The v9 change has not yet been confirmed by live Iris shader compilation or in-game testing. Treat it as a test candidate until the water-surface result is checked in Minecraft.

## Tests

Run from the repository root:

```bash
python -m unittest discover -s tests -v
```
