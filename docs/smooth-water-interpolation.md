Steadfast is free and open-source software developed by coderbot, and can be downloaded from https://modrinth.com/shader/steadfast-shaders (Modrinth), https://www.curseforge.com/minecraft/shaders/steadfast (CurseForge), or https://github.com/coderbot16/Steadfast (GitHub). Anyone can modify and distribute it under the terms of the GNU General Public License, version 3.

# SmoothWater (edit of coderbot's Steadfast)

## Purpose

This patch addresses the visible triangle/grid pattern on Whitecap-displaced water in the 0.9.0 shader-pack source. It is designed to preserve Whitecap's full shaderPackShading value, Whitecap's geometric wave displacement, and Steadfast's water surface effects.

## Source version

The patch anchors were checked against coderbot16/Steadfast revision:

491bbf2da392867260a8af8f1dd90505886264df

This is the source revision corresponding to the 0.9.0 changelog line. It is not a patch for the older 0.8.0 GitHub release ZIP.

## Diagnosis

The standard Iris path stores a vertex normal and tangent in perFace, a flat uint varying. In the fragment shader the packed value is decoded back into one face normal. That design is efficient for normal block faces, whose vertex normals are usually identical. Whitecap tilts water vertex normals to represent the wave slope before Steadfast encodes the face data. The flat encoding then selects one vertex's tilted normal for a whole triangle, which exposes the triangle grid.

## Patch design

The patch adds a separate, default-smooth varying named smoothWaterNormal to the shared lit.vsh / lit.fsh programs. It is enabled only by these water entrypoints:

- gbuffers_water.vsh and gbuffers_water.fsh
- dh_water.vsh and dh_water.fsh

The vertex shader exports FetchWorldNormal() through this varying. The fragment shader substitutes the interpolated normal only when the decoded material ID is WATER.

The packed perFace data and material ID decoder remain intact. All non-water materials keep their original face-normal path. Water vertex displacement, Whitecap shading, Steadfast wave normals, parallax, reflection, refraction, absorption, and caustics are not disabled by the patch.

## Build from the original 0.9.0 ZIP

Keep the original archive unchanged. Run:

    python tools/build_smooth_water_interpolation.py Steadfast-0.9.0.zip Smooth-Water-edit-of-coderbot-Steadfast.zip

The script checks the six expected shader files and insertion anchors before writing an output archive. It refuses to overwrite an existing output, validates ZIP CRC, and verifies that only those six shader files changed.

## Scope and known limitation

This first patch covers the regular Iris water pass and the Distant Horizons water pass. Steadfast's Voxy translucent path uses a separate lit_voxy.fsh implementation and receives face normals through Voxy's parameters.face; that path is not changed here.

The ZIP builder has not yet been run against the original Steadfast-0.9.0.zip in this conversation because that archive was not attached. The builder is tested against source-layout fixtures only. A successful ZIP check is not a substitute for live Iris shader compilation or in-game verification.

## Validation

- GitHub Actions passed all 22 repository tests on the dedicated branch.
- The six-file patch builder passed tests for water-only normal substitution, regular and Distant Horizons entrypoints, preserving non-water per-face data, input ZIP immutability, and output ZIP CRC validation.
- Live Iris GLSL compilation and in-game appearance are not verified yet.

Run locally:

    python -m unittest discover -s tests -v
