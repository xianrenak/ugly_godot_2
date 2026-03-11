from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from _legacy import legacy
from config import Tool2Config
from postprocess import PostprocessResult, apply_postprocess
from script_ast import collect_protected_enum_names, parse_script, rewrite_function_identifiers, rewrite_script_symbols
from source_map import SourceMapEntry, write_mapping, write_source_map


@dataclass(frozen=True)
class RunResult:
    dst: Path
    mapping_out: Path
    source_map_out: Path
    export_path: Path | None
    processed_scripts: int
    renamed_paths: int


def _legacy_options(config: Tool2Config):
    return legacy.ObfuscationOptions(
        functions=config.obfuscation.functions,
        script_symbols=config.obfuscation.script_symbols,
        params=config.obfuscation.params,
        locals=config.obfuscation.locals,
        rename_skip_paths=config.rename.skip_paths,
        preserve_paths=config.rename.preserve_paths,
        skip_class_name_scripts=config.rename.skip_class_name_scripts,
        rename_gd_files=config.rename.gd_files,
        rename_tscn_files=config.rename.tscn_files,
        rename_image_files=config.rename.image_files,
        rename_audio_files=config.rename.audio_files,
    )


def _legacy_local_options(config: Tool2Config):
    return legacy.ObfuscationOptions(
        functions=False,
        script_symbols=False,
        params=config.obfuscation.params,
        locals=config.obfuscation.locals,
        rename_skip_paths=config.rename.skip_paths,
        preserve_paths=config.rename.preserve_paths,
        skip_class_name_scripts=config.rename.skip_class_name_scripts,
        rename_gd_files=config.rename.gd_files,
        rename_tscn_files=config.rename.tscn_files,
        rename_image_files=config.rename.image_files,
        rename_audio_files=config.rename.audio_files,
    )


def _script_symbol_payload(file_manifest: dict[str, object], rel_path: str) -> dict[str, object]:
    payload = file_manifest.get(rel_path, {})
    if not isinstance(payload, dict):
        return {}
    return payload


def _script_symbol_map_from_script(script) -> dict[str, str]:
    return dict(script.script_symbols)


def run(config: Tool2Config) -> RunResult:
    options = _legacy_options(config)
    local_only_options = _legacy_local_options(config)
    legacy.copy_project(config.src, config.dst, force=config.force)
    name_factory = legacy.NameFactory(config.seed)

    path_renames = legacy.discover_file_rename_map(config.dst, name_factory, options)
    renamed_suffixes = {Path(rel_path).suffix.lower() for rel_path in path_renames}
    legacy.copy_selected_godot_state(
        config.src,
        config.dst,
        preserve_uid_cache=not bool(renamed_suffixes & {".gd", ".tscn"}),
        preserve_imported_cache=not bool(
            renamed_suffixes & (legacy.IMAGE_RESOURCE_SUFFIXES | legacy.AUDIO_RESOURCE_SUFFIXES)
        ),
    )
    legacy.apply_file_renames(config.dst, path_renames)
    legacy.rewrite_path_references(config.dst, path_renames)
    legacy.rewrite_project_uid_references(config.dst)

    scripts = legacy.discover_scripts(config.dst)
    obfuscatable_scripts = [
        script
        for script in scripts
        if not legacy.matches_any_pattern(script.rel_path, options.preserve_paths)
    ]
    function_map, file_manifest = legacy.discover_structure(obfuscatable_scripts, name_factory, options)

    ast_modules = {}
    for script in obfuscatable_scripts:
        obfuscated = legacy.replace_identifiers(script, function_map, local_only_options)
        module = parse_script(script.rel_path, obfuscated, legacy)
        ast_modules[script.rel_path] = module

    protected_enums = collect_protected_enum_names(list(ast_modules.values()))

    source_entries: list[SourceMapEntry] = []
    for script in obfuscatable_scripts:
        source_before = script.text
        obfuscated = legacy.replace_identifiers(script, function_map, local_only_options)
        script_module = ast_modules[script.rel_path]
        obfuscated = rewrite_script_symbols(obfuscated, script_module, _script_symbol_map_from_script(script), legacy)
        obfuscated = rewrite_function_identifiers(obfuscated, script_module, function_map, legacy)
        postprocess_module = parse_script(script.rel_path, obfuscated, legacy)
        postprocessed: PostprocessResult = apply_postprocess(
            script.rel_path,
            obfuscated,
            config.postprocess,
            legacy,
            config.seed,
            script_module=postprocess_module,
            protected_enum_names=protected_enums.get(script.rel_path, set()),
        )
        script.path.write_text(postprocessed.code, encoding="utf-8")
        source_entries.append(
            SourceMapEntry(
                path=script.rel_path,
                source_code=source_before,
                output_code=postprocessed.code,
                symbol_renames=_script_symbol_payload(file_manifest, script.rel_path),
                postprocess_actions=postprocessed.actions,
                skipped_items=postprocessed.skipped_items,
            )
        )

    legacy.ensure_project_export_settings(config.dst)
    legacy.ensure_export_preset(config.dst)
    legacy.rewrite_export_paths(config.dst, config.src.name, config.dst.name)
    legacy.ensure_export_excludes(config.dst)

    mapping_payload = {
        "seed": config.seed,
        "preset": config.preset,
        "source": str(config.src),
        "destination": str(config.dst),
        "path_renames": path_renames,
        "functions": function_map,
        "files": file_manifest,
    }
    write_mapping(config.mapping_out, mapping_payload)
    if config.sourcemap.enabled:
        write_source_map(
            config.source_map_out,
            project=config.project_name or config.src.name,
            seed=config.seed,
            preset=config.preset,
            path_renames=path_renames,
            symbol_renames=function_map,
            entries=source_entries,
            compress=config.sourcemap.compress,
        )

    export_path = None
    godot_bin = config.godot_bin
    if godot_bin is None and (config.validate or config.export_macos or config.checks.pre_export_run):
        godot_bin = legacy.default_godot_bin(config.dst)

    if godot_bin is not None and config.validate:
        validation = legacy.run_godot(godot_bin, ["--headless", "--path", str(config.dst), "--quit-after", "240"], config.dst)
        sys.stdout.write(validation.stdout)
        sys.stderr.write(validation.stderr)
        if validation.returncode != 0:
            raise RuntimeError("Godot headless validation failed.")

    if godot_bin is not None and config.checks.pre_export_run:
        ok, output = legacy.run_project_main_scene_check(godot_bin, config.dst, config.checks.pre_export_seconds)
        if output:
            print(output)
        if not ok:
            raise RuntimeError("Pre-export main-scene run failed.")

    if config.export_macos:
        if godot_bin is None:
            raise RuntimeError("--export-macos requires a Godot binary.")
        export_path = config.export_path or legacy.export_path_from_presets(config.dst, "macOS")
        if export_path is None:
            raise RuntimeError("Could not determine export path for macOS preset.")
        export_path.parent.mkdir(parents=True, exist_ok=True)
        final_app_path = legacy.exported_app_path(config.dst, export_path) if export_path.suffix.lower() == ".dmg" else export_path
        staged_bundle_name = legacy.export_bundle_name_from_presets(config.dst, "macOS") or final_app_path.name
        staged_app_path = export_path.parent / staged_bundle_name
        if staged_app_path.exists():
            if staged_app_path.is_dir():
                import shutil

                shutil.rmtree(staged_app_path)
            else:
                staged_app_path.unlink()

        export = legacy.run_godot(
            godot_bin,
            ["--headless", "--path", str(config.dst), "--export-release", "macOS", str(staged_app_path)],
            config.dst,
        )
        sys.stdout.write(export.stdout)
        sys.stderr.write(export.stderr)
        if export.returncode != 0:
            raise RuntimeError("Godot macOS export failed.")

        app_was_modified = False
        if staged_app_path.exists() and config.runtime_dylibs:
            legacy.copy_runtime_dylibs(staged_app_path, list(config.runtime_dylibs))
            app_was_modified = True
        if app_was_modified:
            legacy.codesign_app(staged_app_path)

        app_path = staged_app_path
        if staged_app_path != final_app_path:
            if final_app_path.exists():
                import shutil

                shutil.rmtree(final_app_path)
            staged_app_path.rename(final_app_path)
            app_path = final_app_path

        if export_path.suffix.lower() == ".dmg":
            legacy.build_dmg_from_app(app_path, export_path)

        if config.checks.post_export_run:
            ok, output = legacy.run_exported_app_check(app_path, config.checks.post_export_seconds)
            if output:
                print(output)
            if not ok:
                raise RuntimeError("Post-export app run failed.")

    return RunResult(
        dst=config.dst,
        mapping_out=config.mapping_out,
        source_map_out=config.source_map_out,
        export_path=export_path,
        processed_scripts=len(obfuscatable_scripts),
        renamed_paths=len(path_renames),
    )
