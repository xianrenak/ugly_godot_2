from __future__ import annotations

import datetime as dt
import gzip
import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class SourceMapEntry:
    path: str
    source_code: str
    output_code: str
    symbol_renames: dict[str, object]
    postprocess_actions: list[str]
    skipped_items: list[str]


def write_mapping(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_source_map(
    path: Path,
    *,
    project: str,
    seed: int,
    preset: str,
    path_renames: dict[str, str],
    symbol_renames: dict[str, str],
    entries: list[SourceMapEntry],
    compress: bool,
) -> None:
    payload = {
        "version": "1.0",
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "project": project,
        "seed": seed,
        "preset": preset,
        "path_renames": path_renames,
        "symbol_renames": symbol_renames,
        "scripts": [asdict(entry) for entry in entries],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if compress:
        with gzip.open(path, "wb") as handle:
            handle.write(encoded)
    else:
        path.write_bytes(encoded)
