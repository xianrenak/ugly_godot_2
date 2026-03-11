from __future__ import annotations

import configparser
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class CheckOptions:
    pre_export_run: bool = True
    pre_export_seconds: float = 3.0
    post_export_run: bool = True
    post_export_seconds: float = 5.0


@dataclass(frozen=True)
class ObfuscationOptions:
    functions: bool = True
    script_symbols: bool = True
    params: bool = True
    locals: bool = True


@dataclass(frozen=True)
class RenameOptions:
    gd_files: bool = False
    tscn_files: bool = False
    image_files: bool = False
    audio_files: bool = False
    skip_class_name_scripts: bool = True
    skip_paths: tuple[str, ...] = ()
    preserve_paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class PostprocessOptions:
    strip_comments: bool = True
    strip_empty_lines: bool = True
    strip_extraneous_spacing: bool = True
    strip_editor_annotations: bool = True
    shuffle_top_level: bool = False
    inline_constants: bool = True
    inline_enums: bool = True


@dataclass(frozen=True)
class SourceMapOptions:
    enabled: bool = True
    output_path: Path | None = None
    compress: bool = True


@dataclass(frozen=True)
class Tool2Config:
    project_name: str | None
    config_path: Path | None
    src: Path
    dst: Path
    seed: int
    preset: str
    force: bool
    validate: bool
    export_macos: bool
    godot_bin: Path | None
    export_path: Path | None
    mapping_out: Path
    source_map_out: Path
    runtime_dylibs: tuple[Path, ...] = ()
    checks: CheckOptions = field(default_factory=CheckOptions)
    obfuscation: ObfuscationOptions = field(default_factory=ObfuscationOptions)
    rename: RenameOptions = field(default_factory=RenameOptions)
    postprocess: PostprocessOptions = field(default_factory=PostprocessOptions)
    sourcemap: SourceMapOptions = field(default_factory=SourceMapOptions)


PRESET_DEFAULTS = {
    "balanced": {
        "force": True,
        "validate": True,
        "export_macos": False,
        "checks.pre_export_run": True,
        "checks.pre_export_seconds": 3.0,
        "checks.post_export_run": True,
        "checks.post_export_seconds": 5.0,
        "obfuscation.functions": True,
        "obfuscation.script_symbols": True,
        "obfuscation.params": True,
        "obfuscation.locals": True,
        "rename.gd_files": False,
        "rename.tscn_files": False,
        "rename.image_files": False,
        "rename.audio_files": False,
        "rename.skip_class_name_scripts": True,
        "postprocess.strip_comments": True,
        "postprocess.strip_empty_lines": True,
        "postprocess.strip_extraneous_spacing": True,
        "postprocess.strip_editor_annotations": True,
        "postprocess.shuffle_top_level": False,
        "postprocess.inline_constants": True,
        "postprocess.inline_enums": True,
        "sourcemap.enabled": True,
        "sourcemap.compress": True,
    },
    "aggressive": {
        "force": True,
        "validate": True,
        "export_macos": False,
        "checks.pre_export_run": True,
        "checks.pre_export_seconds": 3.0,
        "checks.post_export_run": True,
        "checks.post_export_seconds": 5.0,
        "obfuscation.functions": True,
        "obfuscation.script_symbols": True,
        "obfuscation.params": True,
        "obfuscation.locals": True,
        "rename.gd_files": True,
        "rename.tscn_files": True,
        "rename.image_files": False,
        "rename.audio_files": False,
        "rename.skip_class_name_scripts": True,
        "postprocess.strip_comments": True,
        "postprocess.strip_empty_lines": True,
        "postprocess.strip_extraneous_spacing": True,
        "postprocess.strip_editor_annotations": True,
        "postprocess.shuffle_top_level": True,
        "postprocess.inline_constants": True,
        "postprocess.inline_enums": True,
        "sourcemap.enabled": True,
        "sourcemap.compress": True,
    },
}


def config_dir() -> Path:
    return Path(__file__).resolve().parent / "configs"


def config_path_for_project(project_name: str) -> Path:
    return config_dir() / f"{project_name}.ini"


def default_config_path(project_name: str | None = None) -> Path | None:
    if project_name:
        candidate = config_path_for_project(project_name)
        return candidate if candidate.exists() else None

    candidates = sorted(config_dir().glob("*.ini"))
    if len(candidates) == 1:
        return candidates[0]
    return None


def parse_list_value(raw: str) -> list[str]:
    normalized = raw.replace(",", "\n")
    return [part.strip() for part in normalized.splitlines() if part.strip()]


def resolve_path(value: str | None, base_dir: Path) -> Path | None:
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return path


def _maybe_bool(parser: configparser.ConfigParser, section: str, key: str) -> bool | None:
    return parser.getboolean(section, key, fallback=None) if parser.has_section(section) else None


def _maybe_str(parser: configparser.ConfigParser, section: str, key: str) -> str | None:
    return parser.get(section, key, fallback=None) if parser.has_section(section) else None


def load_raw_config(path: Path | None) -> dict[str, object]:
    if path is None or not path.exists():
        return {"project_name": path.stem if path else None, "config_path": path}

    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")
    base_dir = path.parent
    raw: dict[str, object] = {
        "project_name": path.stem,
        "config_path": path,
        "preset": _maybe_str(parser, "project", "preset"),
        "src": resolve_path(_maybe_str(parser, "project", "src"), base_dir),
        "dst": resolve_path(_maybe_str(parser, "project", "dst"), base_dir),
        "seed": int(_maybe_str(parser, "project", "seed")) if _maybe_str(parser, "project", "seed") else None,
        "force": _maybe_bool(parser, "project", "force"),
        "validate": _maybe_bool(parser, "project", "validate"),
        "export_macos": _maybe_bool(parser, "export", "macos"),
        "godot_bin": resolve_path(_maybe_str(parser, "godot", "bin"), base_dir),
        "export_path": resolve_path(_maybe_str(parser, "export", "export_path"), base_dir),
        "mapping_out": resolve_path(_maybe_str(parser, "project", "mapping_out"), base_dir),
        "source_map_out": resolve_path(_maybe_str(parser, "sourcemap", "output_path"), base_dir),
    }

    raw_dylibs = _maybe_str(parser, "runtime", "dylibs") or ""
    raw["runtime_dylibs"] = tuple(
        path
        for path in (resolve_path(entry, base_dir) for entry in parse_list_value(raw_dylibs))
        if path is not None
    )
    raw["checks.pre_export_run"] = _maybe_bool(parser, "checks", "pre_export_run")
    raw["checks.pre_export_seconds"] = (
        float(_maybe_str(parser, "checks", "pre_export_seconds"))
        if _maybe_str(parser, "checks", "pre_export_seconds")
        else None
    )
    raw["checks.post_export_run"] = _maybe_bool(parser, "checks", "post_export_run")
    raw["checks.post_export_seconds"] = (
        float(_maybe_str(parser, "checks", "post_export_seconds"))
        if _maybe_str(parser, "checks", "post_export_seconds")
        else None
    )

    raw["obfuscation.functions"] = _maybe_bool(parser, "obfuscation", "functions")
    raw["obfuscation.script_symbols"] = _maybe_bool(parser, "obfuscation", "script_symbols")
    raw["obfuscation.params"] = _maybe_bool(parser, "obfuscation", "params")
    raw["obfuscation.locals"] = _maybe_bool(parser, "obfuscation", "locals")

    raw["rename.gd_files"] = _maybe_bool(parser, "rename", "gd_files")
    raw["rename.tscn_files"] = _maybe_bool(parser, "rename", "tscn_files")
    raw["rename.image_files"] = _maybe_bool(parser, "rename", "image_files")
    raw["rename.audio_files"] = _maybe_bool(parser, "rename", "audio_files")
    raw["rename.skip_class_name_scripts"] = _maybe_bool(parser, "rename", "skip_class_name_scripts")
    raw["rename.skip_paths"] = tuple(parse_list_value(_maybe_str(parser, "rename", "skip_paths") or ""))
    raw["rename.preserve_paths"] = tuple(parse_list_value(_maybe_str(parser, "rename", "preserve_paths") or ""))

    raw["postprocess.strip_comments"] = _maybe_bool(parser, "postprocess", "strip_comments")
    raw["postprocess.strip_empty_lines"] = _maybe_bool(parser, "postprocess", "strip_empty_lines")
    raw["postprocess.strip_extraneous_spacing"] = _maybe_bool(parser, "postprocess", "strip_extraneous_spacing")
    raw["postprocess.strip_editor_annotations"] = _maybe_bool(parser, "postprocess", "strip_editor_annotations")
    raw["postprocess.shuffle_top_level"] = _maybe_bool(parser, "postprocess", "shuffle_top_level")
    raw["postprocess.inline_constants"] = _maybe_bool(parser, "postprocess", "inline_constants")
    raw["postprocess.inline_enums"] = _maybe_bool(parser, "postprocess", "inline_enums")

    raw["sourcemap.enabled"] = _maybe_bool(parser, "sourcemap", "enabled")
    raw["sourcemap.compress"] = _maybe_bool(parser, "sourcemap", "compress")
    return raw


def _resolve_value(*values):
    for value in values:
        if value is not None:
            return value
    return None


def build_config(args) -> Tool2Config:
    config_path = Path(args.config).expanduser().resolve() if args.config else default_config_path(args.project)
    raw = load_raw_config(config_path)
    project_name = args.project or raw.get("project_name")
    preset = args.preset or raw.get("preset") or "balanced"
    if preset not in PRESET_DEFAULTS:
        raise ValueError(f"Unsupported preset: {preset}")

    preset_defaults = PRESET_DEFAULTS[preset]
    src = _resolve_value(Path(args.src).expanduser().resolve() if args.src else None, raw.get("src"))
    dst = _resolve_value(Path(args.dst).expanduser().resolve() if args.dst else None, raw.get("dst"))
    if src is None or dst is None:
        raise ValueError("Both src and dst must be configured via CLI or config file.")

    seed = int(_resolve_value(args.seed, raw.get("seed"), 1337))
    force = bool(_resolve_value(args.force, raw.get("force"), preset_defaults["force"]))
    validate = bool(_resolve_value(args.validate, raw.get("validate"), preset_defaults["validate"]))
    export_macos = bool(_resolve_value(args.export_macos, raw.get("export_macos"), preset_defaults["export_macos"]))
    godot_bin = _resolve_value(Path(args.godot_bin).expanduser().resolve() if args.godot_bin else None, raw.get("godot_bin"))
    export_path = _resolve_value(Path(args.export_path).expanduser().resolve() if args.export_path else None, raw.get("export_path"))

    mapping_out = _resolve_value(
        Path(args.mapping_out).expanduser().resolve() if args.mapping_out else None,
        raw.get("mapping_out"),
        (dst / "_obfuscation" / "mapping.json").resolve(),
    )
    source_map_out = _resolve_value(
        Path(args.source_map_out).expanduser().resolve() if args.source_map_out else None,
        raw.get("source_map_out"),
        (dst / "_obfuscation" / "source_map.json.gz").resolve(),
    )

    checks = CheckOptions(
        pre_export_run=bool(_resolve_value(args.pre_export_run, raw.get("checks.pre_export_run"), preset_defaults["checks.pre_export_run"])),
        pre_export_seconds=float(_resolve_value(args.pre_export_seconds, raw.get("checks.pre_export_seconds"), preset_defaults["checks.pre_export_seconds"])),
        post_export_run=bool(_resolve_value(args.post_export_run, raw.get("checks.post_export_run"), preset_defaults["checks.post_export_run"])),
        post_export_seconds=float(_resolve_value(args.post_export_seconds, raw.get("checks.post_export_seconds"), preset_defaults["checks.post_export_seconds"])),
    )
    obfuscation = ObfuscationOptions(
        functions=bool(_resolve_value(args.functions, raw.get("obfuscation.functions"), preset_defaults["obfuscation.functions"])),
        script_symbols=bool(_resolve_value(args.script_symbols, raw.get("obfuscation.script_symbols"), preset_defaults["obfuscation.script_symbols"])),
        params=bool(_resolve_value(args.params, raw.get("obfuscation.params"), preset_defaults["obfuscation.params"])),
        locals=bool(_resolve_value(args.locals, raw.get("obfuscation.locals"), preset_defaults["obfuscation.locals"])),
    )
    rename = RenameOptions(
        gd_files=bool(_resolve_value(args.rename_gd_files, raw.get("rename.gd_files"), preset_defaults["rename.gd_files"])),
        tscn_files=bool(_resolve_value(args.rename_tscn_files, raw.get("rename.tscn_files"), preset_defaults["rename.tscn_files"])),
        image_files=bool(_resolve_value(args.rename_image_files, raw.get("rename.image_files"), preset_defaults["rename.image_files"])),
        audio_files=bool(_resolve_value(args.rename_audio_files, raw.get("rename.audio_files"), preset_defaults["rename.audio_files"])),
        skip_class_name_scripts=bool(
            _resolve_value(
                args.skip_class_name_scripts,
                raw.get("rename.skip_class_name_scripts"),
                preset_defaults["rename.skip_class_name_scripts"],
            )
        ),
        skip_paths=tuple(raw.get("rename.skip_paths", ())),
        preserve_paths=tuple(raw.get("rename.preserve_paths", ())),
    )
    postprocess = PostprocessOptions(
        strip_comments=bool(
            _resolve_value(args.strip_comments, raw.get("postprocess.strip_comments"), preset_defaults["postprocess.strip_comments"])
        ),
        strip_empty_lines=bool(
            _resolve_value(
                args.strip_empty_lines,
                raw.get("postprocess.strip_empty_lines"),
                preset_defaults["postprocess.strip_empty_lines"],
            )
        ),
        strip_extraneous_spacing=bool(
            _resolve_value(
                args.strip_extraneous_spacing,
                raw.get("postprocess.strip_extraneous_spacing"),
                preset_defaults["postprocess.strip_extraneous_spacing"],
            )
        ),
        strip_editor_annotations=bool(
            _resolve_value(
                args.strip_editor_annotations,
                raw.get("postprocess.strip_editor_annotations"),
                preset_defaults["postprocess.strip_editor_annotations"],
            )
        ),
        shuffle_top_level=bool(
            _resolve_value(
                args.shuffle_top_level,
                raw.get("postprocess.shuffle_top_level"),
                preset_defaults["postprocess.shuffle_top_level"],
            )
        ),
        inline_constants=bool(
            _resolve_value(
                args.inline_constants,
                raw.get("postprocess.inline_constants"),
                preset_defaults["postprocess.inline_constants"],
            )
        ),
        inline_enums=bool(
            _resolve_value(
                args.inline_enums,
                raw.get("postprocess.inline_enums"),
                preset_defaults["postprocess.inline_enums"],
            )
        ),
    )
    sourcemap = SourceMapOptions(
        enabled=bool(_resolve_value(args.source_map_enabled, raw.get("sourcemap.enabled"), preset_defaults["sourcemap.enabled"])),
        output_path=source_map_out,
        compress=bool(_resolve_value(args.source_map_compress, raw.get("sourcemap.compress"), preset_defaults["sourcemap.compress"])),
    )

    return Tool2Config(
        project_name=project_name,
        config_path=config_path,
        src=src,
        dst=dst,
        seed=seed,
        preset=preset,
        force=force,
        validate=validate,
        export_macos=export_macos,
        godot_bin=godot_bin,
        export_path=export_path,
        mapping_out=mapping_out,
        source_map_out=source_map_out,
        runtime_dylibs=tuple(raw.get("runtime_dylibs", ())),
        checks=checks,
        obfuscation=obfuscation,
        rename=rename,
        postprocess=postprocess,
        sourcemap=sourcemap,
    )
