# Steadfast 0.9.0 × Whitecap water-shading patch

## Target

This patch targets the official Steadfast 0.9.0 shader pack.

- Upstream repository: [coderbot16/Steadfast](https://github.com/coderbot16/Steadfast)
- Source commit: `707bc7a1596ffe55edd8c72e0fadad62091247cf`
- Release page: [Steadfast 0.9.0](https://modrinth.com/shader/steadfast-shaders/version/0.9.0)

The builder checks Git blob SHA-1 values for the four source files copied into the 0.9.0 archive. These are Git object hashes (including the Git blob header), not plain SHA-1 hashes of the file bytes. It stops rather than patching an unrecognized revision.

## Issue and patch design

Whitecap tilts water vertex normals before Steadfast encodes its `perFace` value. Because `perFace` is flat-qualified, adjacent triangles can receive different provoking-vertex normals. The resulting water-shading frame can change abruptly across the mesh.

The patch separates the stable face frame from the smooth Whitecap normal:

1. Top water faces use an axis-aligned face normal and a block-aligned tangent in the flat `perFace` data.
2. The vertex shader exports the Whitecap normal as a smoothly interpolated varying.
3. Water shading builds its TBN from that smooth normal while retaining the stable face normal for top/side and parallax classification.

The Voxy shader has no smoothly interpolated Whitecap vertex-normal varying, so its call passes the Voxy face normal in the new parameter slot; this fixes the shifted GLSL arguments without pretending Voxy supplies smooth Whitecap normals.

The patch does not disable Whitecap `shaderPackShading`, geometric water displacement, or foam. Steadfast's procedural water waves, refraction, reflections, parallax, and water absorption remain enabled.

## Files changed in the generated archive

- `shaders/program/world/lit.vsh`
- `shaders/program/world/lit.fsh`
- `shaders/environment/lighting/translucent.slang`
- `shaders/program/world/lit_voxy.fsh`

The builder verifies the input source hashes and patch anchors, writes a new ZIP, checks ZIP CRC integrity, and confirms that exactly these four files changed.

## Build

Place the official `Steadfast-0.9.0.zip` in the working directory and run:

```bash
python tools/build_steadfast_whitecap_water_fix.py Steadfast-0.9.0.zip
```

The default output is `Steadfast-0.9.0-patch.zip`. An optional output path can be supplied as the second argument.

## Validation status

The source revision and builder checks are pinned to Steadfast 0.9.0. Regression tests are included, but a patched ZIP has not been generated here, and live Iris compilation and in-game appearance remain unverified. Treat this as a test candidate until it has been built and checked in Minecraft.
