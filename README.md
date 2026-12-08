# Steadfast 0.9.0 — Whitecap smooth-water patch

This patch targets the visible triangle/grid pattern that can appear on Whitecap-displaced water with Steadfast 0.9.0.

## What it fixes

- **Faceted water normals:** avoids using one flat, per-triangle normal for Whitecap's wave-tilted water surface.
- **Smooth wave shading:** passes Whitecap's vertex normal separately as a smoothly interpolated value and uses it for water shading.
- **Water-only change:** substitutes the smooth normal only for water materials; the packed per-face material data and original normal path for non-water materials remain unchanged.
- **Render paths:** covers the regular Iris water pass and the Distant Horizons water pass.

## Preserved behavior and limitations

Whitecap's `shaderPackShading`, geometric water displacement and foam remain enabled. Steadfast's procedural waves, refraction, reflections, parallax and absorption are not disabled. The separate Voxy translucent rendering path is outside this patch's documented scope.

The patch's source transformations and archive structure have automated checks, but live Iris shader compilation and in-game appearance have not been confirmed in the published patch workflow. Treat it as a compatibility patch to validate in your own setup.

## Download and install

[Download Steadfast-0.9.0-patch.zip](https://raw.githubusercontent.com/heeyyooy/Shaders-Patch/main/Steadfast-0.9.0-patch.zip)

Place the ZIP directly into `.minecraft/shaderpacks`; do not extract it.

[Browse shader files](https://github.com/heeyyooy/Shaders-Patch/tree/Steadfast-0.9.0-patch/shaders)
