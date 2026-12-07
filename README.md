Steadfast is free and open-source software developed by coderbot, and can be downloaded from https://modrinth.com/shader/steadfast-shaders (Modrinth), https://www.curseforge.com/minecraft/shaders/steadfast (CurseForge), or https://github.com/coderbot16/Steadfast (GitHub). Anyone can modify and distribute it under the terms of the GNU General Public License, version 3.

# Photon v1.4 × Whitecap 2.4.2 — compatibility work

This repository contains independent shader-compatibility investigations. The original shader packs remain separate; no changes are made to upstream repositories.

## SmoothWater (edit of coderbot's Steadfast)

A separate branch adds a patch builder for smoothly interpolated Whitecap water normals in the 0.9.0 source layout. It preserves the original flat per-face material encoding and only substitutes the normal for water materials.

See [the patch notes and build instructions](docs/smooth-water-interpolation.md). The builder expects the original Steadfast-0.9.0.zip and produces a separately named archive.

## Photon v1.4 × Whitecap 2.4.2

The working v6 compatibility build restores Whitecap beach wash without damaging Photon's packed G-buffer. The v9 water-face TBN fix was separately confirmed by the user to remove the visible triangle grid while retaining full Whitecap wave shading.

Historical v7/v8 experiments are not final fixes; see the corresponding branch history for details.
