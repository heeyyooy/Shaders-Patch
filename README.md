# Steadfast 0.9.0 patch

A Whitecap water-shading compatibility patch for the official Steadfast 0.9.0 shader pack.

## Output

`Steadfast-0.9.0-patch.zip`

## Build

Place the unmodified official `Steadfast-0.9.0.zip` in the working directory, then run:

```bash
python tools/build_steadfast_whitecap_water_fix.py Steadfast-0.9.0.zip
```

The builder writes `Steadfast-0.9.0-patch.zip` by default. You can also pass an explicit output path:

```bash
python tools/build_steadfast_whitecap_water_fix.py Steadfast-0.9.0.zip custom-output.zip
```

The builder verifies the Git blob SHA-1 values of the four affected files against the official 0.9.0 source commit. It refuses to patch a different Steadfast revision. Only these files are changed:

- `shaders/program/world/lit.vsh`
- `shaders/program/world/lit.fsh`
- `shaders/environment/lighting/translucent.slang`
- `shaders/program/world/lit_voxy.fsh`

The Voxy-specific shader call passes its flat face normal into the new `whitecapWaterNormal` parameter slot. Voxy does not expose the per-vertex smooth Whitecap varying used by Steadfast's regular chunk shader, but the parameter list stays type-correct and the LOD shader can compile.

The patch keeps Whitecap geometric displacement and `shaderPackShading`, as well as Steadfast's procedural waves, refraction, reflections, and water absorption. It uses a stable face normal for face classification and a smoothly interpolated Whitecap normal for the water-shading frame.

## Validation status

- The patch is pinned to the official Steadfast 0.9.0 source files.
- The builder and regression tests are present in this branch.
- No patched ZIP is committed to the repository. The archive is generated locally from the official source ZIP.
- Live Iris shader compilation and in-game appearance have not yet been verified.

## Tests

Run from the repository root:

```bash
python -m unittest discover -s tests -v
```
