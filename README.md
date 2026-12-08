# Photon v1.4 — Whitecap and Voxy compatibility patch

This patch adapts Photon v1.4 to Whitecap 2.4.2 water and terrain rendering, and includes a targeted workaround for Voxy LOD screen-space shadow banding.

## What it fixes

- **Whitecap water output:** routes Whitecap's water/foam output to the visible water colour instead of Photon's refraction-data attachment.
- **Wet sand and shoreline wash:** restores Whitecap's terrain-colour effect on solid surfaces in both the regular (non-LOD) path and the Voxy path.
- **Water triangle/grid artifacts:** uses a stable face TBN for water projection and top/side classification while retaining smoothly interpolated Whitecap normals and tangents for water shading.
- **Voxy LOD SSRT banding:** applies a targeted depth-coordinate workaround for screen-space ray-traced shadows on distant Voxy terrain. This can reduce or suppress SSRT on Voxy LODs; it is not a complete replacement for correctly ray-traced LOD shadows.

## Preserved behavior and limitations

Whitecap shading and geometric wave displacement remain enabled, as do Photon's native `WATER_DISPLACEMENT` and `WATER_WAVES` settings. Voxy's native translucent water G-buffer remains on its original target. Photon's conventional shadow-map shaders (`shadow.vsh` / `shadow.fsh`) and cloud-shadow implementation are not modified by this patch.

## Download and install

[Download photon_v1.4-patch.zip](https://raw.githubusercontent.com/heeyyooy/Shaders-Patch/main/photon_v1.4-patch.zip)

Place the ZIP directly into `.minecraft/shaderpacks`; do not extract it.

[Browse shader files](https://github.com/heeyyooy/Shaders-Patch/tree/photon_v1.4-patch/shaders)
