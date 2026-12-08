# Photon v1.4 — Whitecap and Voxy compatibility

The `photon_v1.4.zip` file in this branch is the **complete shader pack**. The water compatibility changes are built directly into that ZIP; there is no separate patch archive to apply.

## Included changes

- Whitecap 2.4.2 water compatibility.
- Stable water face-TBN for water projection and top/side classification while retaining smooth Whitecap normals for shading and reflections.
- No-LOD Whitecap terrain albedo uses colortex15, which is not reserved by a LOD renderer.

## Voxy render-target isolation

Voxy owns `colortex16` for its distant-water G-buffer and declares its translucent outputs as `[13, 16]`. The ordinary Photon solid-terrain pass therefore keeps its original output targets `[1]` / `[1, 2]` when VOXY is defined. The Whitecap albedo marker is not written to or sampled from colortex16. This avoids changing Voxy's render-target flip/ownership during the opaque terrain pass.

Original Photon `shadow.vsh` and `shadow.fsh` are preserved byte-for-byte.

## Files

- `photon_v1.4.zip` — ready-to-use full shader pack.
- `photon_v1.4-original.zip` — untouched original archive retained as a rollback source.

## Rebuild

From the repository root:

```bash
python tools/build_photon_v1_4_ready.py photon_v1.4-original.zip photon_v1.4.zip
```

The build verifies the original Photon v1.4 SHA-1, creates the Whitecap/VOXY-compatible base, applies the water face-TBN change, and verifies ZIP integrity, exact changed-file set, Voxy's exclusive colortex16 ownership, and unchanged original shadow programs.

## Validation

Automated tests cover the render-target layout, Whitecap water TBN, Voxy buffer isolation, and original Photon shadow-program preservation. Static ZIP checks do not replace in-game validation with the exact Iris/Voxy configuration.
