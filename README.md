# tool_2

`tool_2` is a gdmaim-inspired Godot obfuscation pipeline implemented in Python.

It keeps the existing repo workflow of:

1. Copy source project to an ugly destination.
2. Rename files and rewrite internal paths in the copy.
3. Obfuscate GDScript identifiers.
4. Apply gdmaim-style post-processing.
5. Validate and optionally export the ugly project.

The current implementation now includes a first-pass Python AST layer under `tool_2/script_ast/` for:

- parsing top-level `func`, `const`, and `enum`
- rewriting function declarations and bare/`.bind()` calls
- AST-aware constant and enum inlining before text cleanup

## Reference

The repository keeps a local reference clone of gdmaim under:

- `_references/gdmaim`

That clone is read-only reference material for post-processing and source-map behavior. `tool_2` does not load gdmaim as a runtime dependency.

## Usage

```bash
python3 tool_2/run.py --project frog_mini
```

Useful overrides:

```bash
python3 tool_2/run.py \
  --project frog_mini \
  --preset aggressive \
  --export-macos \
  --export-path /Users/xrak/godot_export/frog_mini_ugly/frog_mini_ugly.dmg
```

## Config

`tool_2/configs/frog_mini.ini` is the first project config.

Sections:

- `[project]`
- `[export]`
- `[godot]`
- `[runtime]`
- `[checks]`
- `[obfuscation]`
- `[rename]`
- `[postprocess]`
- `[sourcemap]`

## Current scope

The first version is tuned for `frog_mini` and balanced-mode safety:

- keeps Godot lifecycle callbacks stable
- preserves string-based method references such as `call_deferred("...")`
- supports top-level `const` and named `enum` inlining
- writes both `mapping.json` and `source_map.json.gz`

Known limits:

- no Godot editor plugin
- no feature-tag preprocessor
- no line-perfect source maps
- no bytecode export mode
- AST coverage is still partial; control-flow and expression trees are not fully modeled yet
