# Photon v1.4 patch

The complete Photon v1.4 source archive is stored as `photon_v1.4.zip` in this branch.

A Whitecap compatibility patch for the official Photon v1.4 shader pack. It separates the stable water-face basis used for projection and classification from the smoothly interpolated Whitecap normal used for lighting.

## Output

`photon_v1.4-patch.zip`

## Build

Start from the clean official Photon v1.4 archive and build the corrected Voxy-safe compatibility base:

```bash
python tools/build_compatibility_fix.py photon_v1.4.zip Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip
```

Then apply the water-face patch:

```bash
python tools/build_water_face_tbn_test.py Photon_v1.4_Whitecap_Compatibility_Fix_v6_Rebuilt.zip
```

The second command writes `photon_v1.4-patch.zip` in the current directory. An optional second argument can be supplied to choose a different output path.

**Important:** use this branch's corrected `build_compatibility_fix.py`. Do not use the older builder that moved Voxy's water G-buffer from `colortex16` to `colortex2`. Photon reserves `colortex2` for normal/specular data; reusing it for Voxy water causes a render-target collision. The corrected builder preserves Voxy's original `colortex16` water G-buffer and Photon `colortex2` normal/specular buffer.

The Voxy terrain albedo marker shares `colortex16` with an alpha-zero marker. Deferred shading checks Voxy's translucent depth before reading that marker, so the water G-buffer is not mistaken for terrain albedo.

The compatibility build changes five shader files; the follow-up water-face patch changes only:

- `shaders/program/gbuffers_all_translucent.fsh`

It preserves Whitecap `shaderPackShading`, Whitecap geometric water displacement, Photon `WATER_DISPLACEMENT`, and Photon `WATER_WAVES`. The patch uses a stable block-face TBN for water projection and classification while retaining smooth Whitecap normals for shading and reflections.

## Validation status

- Static compatibility checks verify that Voxy keeps draw buffers `[13, 16]`, Photon keeps `colortex2` for normal/specular data, and the corrected Voxy depth guard is present.
- The v9 water-face patch changes only the translucent water fragment shader and passes structural regression tests plus ZIP CRC / one-file-only checks.
- Neither the compatibility base nor v9 has been confirmed by live Iris shader compilation or in-game testing. Treat the archive as a test candidate until checked in Minecraft.

## Tests

Run from the repository root:

```bash
python -m unittest discover -s tests -v
```
