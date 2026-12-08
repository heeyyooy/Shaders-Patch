# Shader Packs

Compatibility patches for Photon v1.4 and Steadfast 0.9.0, focused on Whitecap water rendering.

## Downloads

- [Photon v1.4 — photon_v1.4-patch.zip](https://raw.githubusercontent.com/heeyyooy/Shaders-Patch/main/photon_v1.4-patch.zip)
- [Steadfast 0.9.0 — Steadfast-0.9.0-patch.zip](https://raw.githubusercontent.com/heeyyooy/Shaders-Patch/main/Steadfast-0.9.0-patch.zip)

## Photon v1.4 patch

- Corrects Whitecap water/foam output routing and restores wet-sand/shoreline colour on solid terrain.
- Includes a stable water face-TBN path to reduce triangle/grid artifacts while retaining smooth Whitecap wave normals for shading.
- Preserves Voxy's native translucent-water G-buffer and adds a targeted Voxy LOD SSRT depth-coordinate workaround for banding. SSRT may be reduced or suppressed on distant Voxy LOD terrain.
- Does not modify Photon's conventional shadow-map shaders or cloud-shadow implementation.

## Steadfast 0.9.0 patch

- Targets the triangle/grid pattern on Whitecap-displaced water by separating the stable per-face material frame from the smoothly interpolated wave normal.
- Applies the smooth normal to water only, in regular Iris and Distant Horizons water passes.
- Preserves Whitecap shading, geometric displacement and foam, along with Steadfast's procedural waves, refraction, reflections, parallax and absorption.
- The separate Voxy translucent path is outside the documented scope; live Iris compilation and in-game appearance have not been confirmed in the published workflow.

Both ZIPs have the shaderpack files at the archive root, including `shaders/`. Put the ZIP directly into `.minecraft/shaderpacks`; do not extract it.

Browse: [Photon shader files](https://github.com/heeyyooy/Shaders-Patch/tree/photon_v1.4-patch/shaders) · [Steadfast shader files](https://github.com/heeyyooy/Shaders-Patch/tree/Steadfast-0.9.0-patch/shaders)
