# Steadfast 0.9.0 × Whitecap — smooth water-normal test

## Target

This patch targets the official Steadfast 0.9.0 shader pack.

- Upstream repository: coderbot16/Steadfast
- Exact release commit: 707bc7a1596ffe55edd8c72e0fadad62091247cf
- Release date: 2026-10-24
- Release page: https://modrinth.com/shader/steadfast-shaders/version/0.9.0

The builder is pinned to the exact SHA-1 hashes of the three source files copied into the 0.9.0 ZIP by upstream build.sh. It refuses to modify a different shader-pack revision.

## Diagnosis

Steadfast's common world vertex shader reads worldNormal and packs it into flat out uint perFace. The packed value is decoded in lit.fsh and passed to TranslucentLighting. Whitecap changes the water vertex normal before Steadfast reads it. Because perFace is flat-qualified, each triangle receives one provoking vertex's wave-tilted normal instead of a smoothly interpolated normal. Steadfast then constructs its water TBN from this face normal, so the water-wave frame can change abruptly between adjacent triangles.

## Patch design

1. Stable face frame: for top water faces only, perFace stores an axis-aligned up normal and a snapped horizontal tangent. The patch reuses Steadfast's existing at_midBlock.y < -23.0 top-water-face threshold.
2. Smooth Whitecap normal: lit.vsh additionally exports the fetched normal as a smoothly interpolated varying. lit.fsh forwards it to TranslucentLighting.
3. Water shading: TranslucentLighting uses the flat face normal for top/side and parallax classification, but builds the water TBN from the smoothly interpolated Whitecap normal. Steadfast's existing procedural water-normal function remains enabled.

The patch does not disable Whitecap shaderPackShading, Whitecap geometric water displacement or foam, or Steadfast's procedural waves, refraction, reflections, parallax, or water absorption. Non-water perFace encoding is left unchanged.

## Files changed in the generated ZIP

- shaders/program/world/lit.vsh
- shaders/program/world/lit.fsh
- shaders/environment/lighting/translucent.slang

The builder verifies the input source hashes, checks all patch anchors, writes a new ZIP, runs the ZIP CRC check, and confirms that exactly these three files changed.

## Build the test ZIP

Place the official Steadfast-0.9.0.zip in the working directory and run:

    python tools/build_steadfast_whitecap_water_fix.py Steadfast-0.9.0.zip Steadfast-0.9.0-Whitecap-Smooth-Water.zip

If the source files in the ZIP do not match the official 0.9.0 build, the script stops instead of making a speculative patch.

## Validation status

- Upstream source paths and source-file SHA-1 values verified against the 0.9.0 release commit.
- Builder and regression tests added to this branch.
- The original binary Steadfast-0.9.0.zip was not available in the working files for this task, so a patched archive has not yet been produced here.
- Live Iris GLSL compilation and in-game appearance are not verified. Treat this branch as a test candidate until installed and checked in Minecraft.
