#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from config import build_config
from pipeline import run


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="tool_2: gdmaim-inspired Godot obfuscation pipeline")
    parser.add_argument("--project", help="Load tool_2/configs/<project>.ini")
    parser.add_argument("--config", help="Path to an INI config file.")
    parser.add_argument("--src", help="Source Godot project directory.")
    parser.add_argument("--dst", help="Destination Godot project directory.")
    parser.add_argument("--seed", type=int, help="Stable obfuscation seed.")
    parser.add_argument("--godot-bin", help="Path to the Godot editor binary.")
    parser.add_argument("--export-path", help="Final export output path.")
    parser.add_argument("--mapping-out", help="Path for mapping.json.")
    parser.add_argument("--source-map-out", help="Path for source_map.json.gz.")
    parser.add_argument("--preset", choices=["balanced", "aggressive"], help="Preset to apply before config overrides.")

    bool_action = argparse.BooleanOptionalAction
    parser.add_argument("--force", action=bool_action, default=None, help="Replace the destination if it exists.")
    parser.add_argument("--validate", action=bool_action, default=None, help="Run Godot headless validation.")
    parser.add_argument("--export-macos", action=bool_action, default=None, help="Export a macOS build.")
    parser.add_argument("--pre-export-run", action=bool_action, default=None, help="Run the obfuscated main scene before export.")
    parser.add_argument("--post-export-run", action=bool_action, default=None, help="Run the exported app after export.")
    parser.add_argument("--functions", action=bool_action, default=None, help="Obfuscate regular function names.")
    parser.add_argument("--script-symbols", action=bool_action, default=None, help="Obfuscate top-level script symbols.")
    parser.add_argument("--params", action=bool_action, default=None, help="Obfuscate function parameters.")
    parser.add_argument("--locals", action=bool_action, default=None, help="Obfuscate local variables.")
    parser.add_argument("--rename-gd-files", action=bool_action, default=None, help="Rename .gd files in the ugly copy.")
    parser.add_argument("--rename-tscn-files", action=bool_action, default=None, help="Rename .tscn files in the ugly copy.")
    parser.add_argument("--rename-image-files", action=bool_action, default=None, help="Rename image files in the ugly copy.")
    parser.add_argument("--rename-audio-files", action=bool_action, default=None, help="Rename audio files in the ugly copy.")
    parser.add_argument("--skip-class-name-scripts", action=bool_action, default=None, help="Keep class_name script filenames stable.")
    parser.add_argument("--strip-comments", action=bool_action, default=None, help="Strip comments in post-processing.")
    parser.add_argument("--strip-empty-lines", action=bool_action, default=None, help="Strip empty lines in post-processing.")
    parser.add_argument("--strip-extraneous-spacing", action=bool_action, default=None, help="Strip extra spaces in post-processing.")
    parser.add_argument("--strip-editor-annotations", action=bool_action, default=None, help="Strip annotation-only editor lines.")
    parser.add_argument("--shuffle-top-level", action=bool_action, default=None, help="Shuffle top-level function blocks.")
    parser.add_argument("--inline-constants", action=bool_action, default=None, help="Inline top-level constants.")
    parser.add_argument("--inline-enums", action=bool_action, default=None, help="Inline top-level enums.")
    parser.add_argument("--source-map-enabled", action=bool_action, default=None, help="Write source map output.")
    parser.add_argument("--source-map-compress", action=bool_action, default=None, help="Gzip the source map output.")

    parser.add_argument("--pre-export-seconds", type=float, help="How long to run the obfuscated main scene.")
    parser.add_argument("--post-export-seconds", type=float, help="How long to run the exported app.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    config = build_config(args)
    result = run(config)
    print(f"tool_2 wrote ugly project to {result.dst}")
    print(f"Processed scripts: {result.processed_scripts}")
    print(f"Renamed paths: {result.renamed_paths}")
    print(f"Mapping: {result.mapping_out}")
    print(f"Source map: {result.source_map_out}")
    if result.export_path:
        print(f"Export: {result.export_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
