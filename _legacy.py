from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_legacy_module():
    module_path = Path(__file__).resolve().parents[1] / "tools" / "obfuscate_gd.py"
    spec = importlib.util.spec_from_file_location("tool2_legacy_obfuscate_gd", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load legacy module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


legacy = _load_legacy_module()
