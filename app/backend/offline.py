"""Offline running (job 9, DECISIONS.md D-100). The app and the pipeline never need the network.

One place for (1) the environment switches that keep the model libraries off the network, and (2) the checks that every
model file is on this computer before a stage starts, with a plain message when one is missing. Nothing is ever
downloaded: a missing file stops the stage with a message that names it.

The switches are set in the server process (apply(), called by get_app) and passed to every subprocess (env()), so the
pose script, the helpers and anything they import read them. They change no measure: they only stop network calls.
"""
from __future__ import annotations

import os
from pathlib import Path

from . import paths

# Each switch and what it turns off (library versions of the pipeline environment: huggingface_hub 1.25.1,
# transformers 5.14.1, ultralytics 8.4.108; checked in their source on 2026-12-28).
OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",            # huggingface_hub: no Hub requests; from_pretrained reads the local cache only
    "TRANSFORMERS_OFFLINE": "1",      # the older name of the same switch, still read by huggingface_hub
    "HF_HUB_DISABLE_TELEMETRY": "1",  # huggingface_hub: no usage reports
    "YOLO_OFFLINE": "1",              # ultralytics: is_online() is False, so no DNS probe at import, no analytics events
    "YOLO_AUTOINSTALL": "false",      # ultralytics: never pip-install a missing package at run time
}

VITPOSE_REPO = "usyd-community/vitpose-plus-large"          # the pose model validate_vitpose.py loads (D-002, D-011)
VITPOSE_FILES = ("config.json", "preprocessor_config.json")
VITPOSE_WEIGHTS = ("model.safetensors", "pytorch_model.bin")   # either one
POSE_WEIGHTS = paths.REPO / "validation" / "weights" / "yolov8l-pose.pt"   # person boxes for pose (D-050)
WALL_WEIGHTS = paths.REPO / "validation" / "weights" / "yolov8n.pt"        # empty-wall scan

POSE_WEIGHTS_MISSING = ("The pose model file is missing (validation/weights/yolov8l-pose.pt), so no clip can be "
                        "processed. Link it as app/README.md says (section Needs), then press Retry.")
VITPOSE_MISSING = ("The pose model (ViTPose-L) is not on this computer, so no clip can be processed. The app never "
                   "downloads it. Copy the folder models--usyd-community--vitpose-plus-large into the Hugging Face cache "
                   "({cache}), as app/README.md says (section Needs), then press Retry.")


def apply() -> None:
    """Set the switches in this process, so in-process imports and every subprocess started from here are offline."""
    os.environ.update(OFFLINE_ENV)


def env(base: dict | None = None, **extra) -> dict:
    """An environment for a subprocess: the given one (default: this process's) with the offline switches on."""
    return {**(os.environ if base is None else base), **OFFLINE_ENV, **extra}


def hf_cache_dir() -> Path:
    """Where huggingface_hub looks for cached models (its own order: HF_HUB_CACHE, HF_HOME/hub, XDG_CACHE_HOME, ~/.cache)."""
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"]).expanduser()
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]).expanduser() / "hub"
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache").expanduser()
    return base / "huggingface" / "hub"


def vitpose_snapshot(cache: Path | None = None) -> Path | None:
    """The cached snapshot folder offline loading would use (refs/main), or None when it is missing or incomplete."""
    root = (cache or hf_cache_dir()) / ("models--" + VITPOSE_REPO.replace("/", "--"))
    ref = root / "refs" / "main"
    try:
        snap = root / "snapshots" / ref.read_text().strip()
    except OSError:
        return None
    if all((snap / f).exists() for f in VITPOSE_FILES) and any((snap / f).exists() for f in VITPOSE_WEIGHTS):
        return snap
    return None


def pose_model_problem() -> str | None:
    """None when every file the pose stage loads is on this computer; else the plain message for the first one missing."""
    if not POSE_WEIGHTS.exists():
        return POSE_WEIGHTS_MISSING
    if vitpose_snapshot() is None:
        return VITPOSE_MISSING.format(cache=hf_cache_dir())
    return None
