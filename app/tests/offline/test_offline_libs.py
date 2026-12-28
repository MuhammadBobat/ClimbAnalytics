"""Offline running, the model libraries (job 9, DECISIONS.md D-100). Needs the pipeline python, the YOLO weights and the
cached ViTPose model; skipped when any is missing. About 20 s.

Runs one short script under app/tests/offline/no_network.sh (network blocked, every attempt logged) twice:
- with the app's offline switches (app/backend/offline.py OFFLINE_ENV): ultralytics imports, loads the local weights and
  predicts, and the ViTPose processor loads from the cache, with no network attempt at all;
- without them (the control): the guard must log the attempts the switches prevent, which shows the test can fail.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from app.backend import offline, paths  # noqa: E402

HERE = Path(__file__).parent
WRAP = HERE / "no_network.sh"
SCRIPT = """
import sys
import ultralytics.utils as u, ultralytics.utils.events as ev
from ultralytics import YOLO
import numpy as np
YOLO(sys.argv[1]).predict(np.zeros((64, 64, 3), np.uint8), verbose=False)
from transformers import AutoProcessor
try:
    AutoProcessor.from_pretrained("usyd-community/vitpose-plus-large"); print("PROCESSOR_LOADED")
except Exception as e:
    print("PROCESSOR_FAILED", type(e).__name__)
print("ONLINE", u.ONLINE, "EVENTS", ev.events.enabled)
"""

need = pytest.mark.skipif(not (paths.PIPELINE_PYTHON.exists() and offline.WALL_WEIGHTS.exists() and offline.vitpose_snapshot()),
                          reason="pipeline python, validation/weights/yolov8n.pt or the cached ViTPose model is missing")


def _run(tmp_path: Path, env: dict) -> tuple[str, list[str]]:
    log = tmp_path / "guard.log"
    log.unlink(missing_ok=True)
    script = tmp_path / "probe.py"
    script.write_text(SCRIPT)
    r = subprocess.run([str(WRAP), str(paths.PIPELINE_PYTHON), str(script), str(offline.WALL_WEIGHTS)], cwd=str(REPO),
                       env={**env, "CA_NET_GUARD_LOG": str(log)}, capture_output=True, text=True, timeout=300)
    lines = log.read_text().splitlines() if log.exists() else []
    return r.stdout + r.stderr, lines


@need
def test_model_libraries_make_no_network_attempt_with_the_offline_switches(tmp_path):
    out, attempts = _run(tmp_path, offline.env())
    assert "PROCESSOR_LOADED" in out, out[-2000:]
    assert "ONLINE False EVENTS False" in out
    assert attempts == [], "\n".join(attempts)


@need
def test_control_without_the_switches_the_guard_sees_the_attempts(tmp_path):
    base = {k: v for k, v in os.environ.items() if k not in offline.OFFLINE_ENV}
    out, attempts = _run(tmp_path, base)
    targets = " ".join(attempts)
    assert "one.one.one.one" in targets or "dns.google" in targets, "ultralytics' import-time DNS probe was not seen"
    assert "huggingface.co" in targets, "the Hub lookup of from_pretrained was not seen"
    assert "PROCESSOR_FAILED" in out, "without the switches the model load fails when the network is blocked"
