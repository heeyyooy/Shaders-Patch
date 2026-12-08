# Photon v1.4 — Whitecap and Voxy compatibility

The `photon_v1.4.zip` file in this branch is the **complete shader pack**. The water compatibility changes are built directly into that ZIP; there is no separate patch archive to apply.

## Included changes

- Whitecap 2.4.2 water compatibility.
- Voxy-safe render targets: Voxy water remains in `colortex16`; Photon normal/specular data remains in `colortex2`.
- Stable water face-TBN for water projection and top/side classification while retaining smooth Whitecap normals for shading and reflections.

## Shadow handling

Photon's original `shaders/program/shadow.vsh` and `shaders/program/shadow.fsh` are preserved byte-for-byte. The custom world-space Bayer shadow fade from the previous build was removed; it added a second shadow-boundary implementation instead of relying on Voxy's native Iris/Sodium integration.

The build validates that neither Photon shadow program is changed. ZIP integrity and static checks do not replace in-game testing, so the resulting pack still needs to be checked with the user's exact Voxy/Iris configuration.

## Files

- `photon_v1.4.zip` — ready-to-use full shader pack.
- `photon_v1.4-original.zip` — untouched original archive retained as a rollback source.

## Rebuild

From the repository root:

```bash
python tools/build_photon_v1_4_ready.py photon_v1.4-original.zip photon_v1.4.zip
```

The build verifies the original Photon v1.4 SHA-1, builds the Whitecap/VOXY render-target compatibility base, applies the water face-TBN change, then verifies ZIP integrity, the exact set of modified shader files, and unchanged original shadow programs.
