"""App version facts for Settings, the Method page and the PDF footer (second overnight run, phase 1; CONTRACT.md 0.3.0).

APP_VERSION is the version of this local app (not of the pipeline). CONTRACT_VERSION is the data-contract version in
app/CONTRACT.md. The git commit is read once, when first asked, from the checkout the server runs in; "+changes" is added
when that checkout has uncommitted changes under app/. The pipeline preset is the pose preset new clips are run with
(run_clip.POSE_PRESET, DECISIONS.md D-050); a clip's own preset is in its clip.json settings_used.
"""
from __future__ import annotations

import subprocess
from functools import lru_cache

from . import paths

APP_VERSION = "0.10.0"
CONTRACT_VERSION = "0.10.0"


@lru_cache(maxsize=1)
def git_commit() -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(paths.REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        commit = r.stdout.strip() or None
        if commit:
            d = subprocess.run(["git", "-C", str(paths.REPO), "status", "--porcelain", "--", "app"], capture_output=True, text=True, timeout=5)
            if d.stdout.strip():
                commit += "+changes"
        return commit
    except (OSError, subprocess.SubprocessError):
        return None


def info() -> dict:
    from .run_clip import POSE_PRESET
    return {"app_version": APP_VERSION, "contract_version": CONTRACT_VERSION, "git_commit": git_commit(),
            "pipeline_preset": POSE_PRESET}
