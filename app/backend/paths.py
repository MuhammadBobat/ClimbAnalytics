"""Paths and settings files of the app back end (CONTRACT.md section 2). Nothing here is a pipeline setting."""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app"
CONFIG_DIR = APP / "config"
FRONTEND_DIR = APP / "frontend"
KNOWN_GROUPS_CONFIG = REPO / "validation" / "known_groups_config.json"   # D-004a, D-060 settings (read only)

# The pipeline python (D-038): NumPy 2.3.2. Never modified by the app.
PIPELINE_PYTHON = Path(os.environ.get("CLIMB_PIPELINE_PYTHON", Path.home() / "venvs" / "climbanalytics-np232" / "bin" / "python"))


def data_dir() -> Path:
    """app/data/ unless CLIMB_APP_DATA is set (tests use app/tmp/...). Read on every call."""
    return Path(os.environ.get("CLIMB_APP_DATA", APP / "data"))


def load_json(path: Path):
    return json.loads(Path(path).read_text())


def write_json_atomic(path: Path, obj) -> None:
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2))
    os.replace(tmp, path)
