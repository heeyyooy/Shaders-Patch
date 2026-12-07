# Photon v1.4 × Whitecap 2.4.2 — compatibility investigation

**Status: the first patch did not fix the user's issue. Do not treat it as a working fix.**

Target setup reported for the issue:

- Minecraft 1.21.1 / NeoForge
- Photon v1.4
- Whitecap 2.4.2
- Iris 1.8.14-beta.1
- Sodium 0.8.13
- Voxy present

## What the first experiment changed

The initial experiment swapped the two fragment outputs in `shaders/program/gbuffers_all_translucent.fsh` for the water variant so that `fragment_color` was at location 0. That was based on Whitecap 2.4.2's `ForeignPatch.colorOutput()`, which searches for a `layout(location = 0) out vec4` declaration before injecting its foam pass.

The user tested the patched Photon archive and confirmed that the shoreline artifact and missing foam remained. The output-location remap is therefore **not a verified fix** and must not be recommended as one.

## Next diagnostic step: dump Whitecap's actual Iris shader sources

Whitecap 2.4.2 contains a built-in shader dump hook. Its `ForeignWaves.dump()` method checks the JVM system property:

```
-Dwhitecap.dumpForeign=whitecap-debug
```

Set this as an additional JVM argument in the launcher for the affected Minecraft instance, then launch the game with Photon selected and enter the world so Iris builds the shader pipeline.

Whitecap will create a `whitecap-debug` directory under the game's working directory and write the shader source strings it is testing. The water program files are expected to use the sanitized program name, for example:

- `The_shader_pack_s_water.vert`
- `The_shader_pack_s_water.frag`

The exact filenames in the generated directory are authoritative; upload the whole directory as a ZIP rather than renaming individual files.

Also upload `logs/latest.log` from that same launch. Whitecap logs a reason when its trial compilation rejects the patched program, and in that case it can keep the shader pack's waves while dropping the foam injection.

## Why the dump is needed

Whitecap's status line that the shader pack's water carries its waves only establishes that the water program was patched successfully. It does not by itself prove that the fragment foam injection passed its separate trial compile.

The source dump and matching log let us verify:

1. Which fragment output Whitecap actually identifies as the water colour after Iris/Voxy have transformed the program.
2. Whether the injected `whitecap_foam(...)` call is present in the fragment source.
3. Whether Whitecap's trial compile rejects the foam variant and falls back to waves-only.
4. Whether Voxy or Iris has changed the shader source/outputs before Whitecap's hook runs.

Until those runtime sources are inspected, there is no substantiated replacement patch to ship.
