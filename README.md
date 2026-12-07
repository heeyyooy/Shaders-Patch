# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Reported setup:** Minecraft 1.21.1 / NeoForge, Photon v1.4, Whitecap 2.4.2, Iris 1.8.14-beta.1, Sodium 0.8.13, Voxy.

## Latest runtime dump: NoTerrainWash Test v3

The supplied `whitecap-debug(4).zip` and `latest.log` establish:

- Iris did load `Photon_v1.4_Whitecap_NoTerrainWash_Test_v3.zip`.
- Whitecap reports: `The shader pack's terrain is not shaped the way this Whitecap knows: no wash on its beaches.`
- Whitecap reports: `The shader pack's water carries Whitecap's waves; the pack keeps its own look and reflections.`
- The terrain fragment shader is absent from Whitecap's debug directory because the ground wash hook was rejected.
- The shoreline bands disappeared in-game, but so did the wash/wet-sand effect. This is the intended trade-off of the diagnostic build, not the desired final behavior.

The v3 output declaration strategy therefore successfully isolates the terrain wash hook. The previous v1/v2 attempts did not; their runtime dumps still contained `whitecap_wash(gbuffer_data_0)`.

## Two separate issues now identified

### A. Terrain wash must be adapted to Photon's packed G-buffer

Photon v1.4's `gbuffer_data_0` is packed data, not a regular RGBA colour:

```glsl
gbuffer_data_0.x = pack_unorm_2x8(base_color.rg);
gbuffer_data_0.y = pack_unorm_2x8(base_color.b, material_mask);
gbuffer_data_0.z = pack_unorm_2x8(encode_unit_vector(flat_normal));
gbuffer_data_0.w = pack_unorm_2x8(adjusted_light_levels);
```

Whitecap's generic `whitecap_wash(inout vec4 c)` changes `c.rgb`. Injecting it directly on `gbuffer_data_0` corrupts the packed albedo/material/normal channels. That is the confirmed cause of the magenta/green shoreline bands: disabling the terrain hook removes both the bands and the wet-sand effect.

The correct full fix is **not** to disable terrain wash. Photon needs to expose a separate, ordinary RGBA colour output for Whitecap at fragment-output location 0, keep the existing packed G-buffer output attached to its original target, and then have deferred shading read the washed colour for albedo while continuing to read material ID, normals and light data from the packed G-buffer. A dedicated extra render target is the likely route. Non-terrain solid programs must write a zero mask into that target so overlays/entities cannot reuse stale terrain colour. The wash function only changes RGB, so its alpha can preserve a terrain-valid mask.

This adapter has not yet been implemented or compiled. It requires careful updates to:
- the shared solid fragment program and its `RENDERTARGETS` routing;
- a new cleared colour render target;
- deferred shading's albedo decode;
- any other solid G-buffer writers that can overwrite the depth-tested pixel.

Do not re-enable the old direct `whitecap_wash(gbuffer_data_0)` call.

### B. Water looks blocky under Whitecap's shader-pack mode

The newest debug directory contains only:
- `The_shader_pack_s_water.vert`
- `The_shader_pack_s_water.frag`
- water shadow vertex/fragment sources

The generated water vertex and fragment sources are byte-for-byte identical between the user's preceding v2 runtime dump and the latest v3 runtime dump. The terrain-only opt-out did not change the water stages.

The generated water vertex source has Whitecap's injected function:

```glsl
void whitecap_hostVertex() {
    // ...
    vec3 rel = getVertexPosition().xyz;
    if (whitecap_Lift(rel, true, false, true, h, s, look, rec)) {
        _vert_position.y += h;
        // ...
    }
}
```

It moves the input mesh's existing vertices; it does not create new ones. Photon v1.4 contains no `.geom`, `.tesc`, or `.tese` water shader stages. Whitecap's own displacement GLSL describes this as displacement at a block corner. Therefore the shader-pack integration inherits the water mesh density supplied by Sodium/Minecraft, which can make the deformed water look like a grid of large flat quads.

This visual change is independent of the terrain wash opt-out. The generated water shaders are unchanged between those two diagnostic runs.

A genuinely smoother surface needs denser water geometry or a tessellation/geometry path that evaluates Whitecap's displacement at newly generated vertices. Whitecap 2.4.2's Iris integration deliberately disables its foam varyings when a geometry or tessellation stage exists, so adding such a stage to Photon alone would likely remove water foam. A complete smooth-water fix requires coordinated support for displacement and foam varying propagation through the added stage(s), or a Whitecap-side integration path that owns a higher-density surface.

## Previous experiments

- Water output remap: Whitecap now calls `whitecap_foam(fragment_color)` instead of corrupting `refraction_data`. The user confirmed the bands remained, so this is not the complete fix.
- Disable `SHADOW_COLOR`: the user confirmed no change; not the source of the remaining artifact.
- Terrain marker in the world0 wrapper / shared program: did not disable the terrain hook.
- Explicit `index = 0` on Photon packed terrain output: successfully prevented Whitecap's terrain wash matcher from finding an ordinary location-0 colour output. This removed bands, but it also intentionally removed the beach wash.

## Repository tools

- `patches/photon-v1.4-whitecap.patch` — water output mapping patch.
- `patches/photon-v1.4-whitecap-no-terrain-wash.patch` — terrain opt-out experiment, not a final solution.
- `tools/apply_patch.py` — safe water patch builder.
- `tools/build_no_terrain_wash_test.py` — v3 terrain isolation builder.
- `tools/build_no_shadow_color_test.py` — earlier colour-shadow diagnostic.
- `tools/check_debug_dump.py` — checks the water foam target.
- `tools/check_debug_hooks.py` — checks the terrain and water hooks in a runtime dump.
- `tests/test_patch.py` — structural tests for the output remap and the current opt-out matcher.

No final compatible Photon/Whitecap archive has been produced yet. The terrain adapter and high-density water support remain development work.
