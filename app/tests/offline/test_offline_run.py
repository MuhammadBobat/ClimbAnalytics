"""Offline running, the whole app (job 9, DECISIONS.md D-100). The real server (app/start.sh), the real pose model and a
12 s cut of an own clip, with the network blocked (app/tests/offline/no_network.sh). About 3 minutes.

Checks: the server listens on 127.0.0.1 only; the front end and every file it loads are served; a clip is uploaded,
processed to done and its results, CSV and PDF are read; and the guard log is empty, so nothing in the server, the pose
script or the helpers tried to reach another computer. Scratch data under /tmp (CA_OFFLINE_WORK); port 8770 by default
(CA_OFFLINE_PORT). The clip: CLIMB_OWN_CLIP, else footage/test/IMG_2412.MOV here or in the main checkout. Own clips only.
Skipped when the clip, the weights or the cached ViTPose model is missing.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from app.backend import offline  # noqa: E402

httpx = pytest.importorskip("httpx")
PORT = int(os.environ.get("CA_OFFLINE_PORT", "8770"))
BASE = f"http://127.0.0.1:{PORT}"
WORK = Path(os.environ.get("CA_OFFLINE_WORK", "/tmp/ca-offline-test"))


def _own_clip() -> Path | None:
    cands = [os.environ.get("CLIMB_OWN_CLIP"), REPO / "footage/test/IMG_2412.MOV"]
    try:      # the main checkout of this repository (a worktree has no footage)
        common = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, timeout=10).stdout.strip()
        if common:
            cands.append(Path(common).parent / "footage/test/IMG_2412.MOV")
    except (OSError, subprocess.SubprocessError):
        pass
    return next((Path(c) for c in cands if c and Path(c).exists()), None)


@pytest.fixture(scope="module")
def server():
    clip = _own_clip()
    if clip is None or offline.pose_model_problem():
        pytest.skip("own clip, pose weights or cached ViTPose model missing")
    run = WORK / f"run_{int(time.time())}"
    data, log = run / "data", run / "guard.log"
    data.mkdir(parents=True)
    cut = run / "cut12.MOV"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0", "-t", "12", "-i", str(clip), "-c", "copy", str(cut)], check=True)
    env = {**os.environ, "PORT": str(PORT), "CLIMB_APP_DATA": str(data), "CA_NET_GUARD_LOG": str(log)}
    for k in offline.OFFLINE_ENV:        # the switches must come from the app itself, not from this test's shell
        env.pop(k, None)
    out = open(run / "server.log", "w")
    p = subprocess.Popen([str(REPO / "app/tests/offline/no_network.sh"), str(REPO / "app/start.sh")], cwd=str(REPO), env=env,
                         stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    client = httpx.Client(base_url=BASE, timeout=60)
    for _ in range(120):
        try:
            if client.get("/api/settings").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.5)
    else:
        os.killpg(p.pid, signal.SIGTERM)
        pytest.fail("server did not start: " + (run / "server.log").read_text()[-2000:])
    yield {"client": client, "cut": cut, "log": log, "run": run, "pid": p.pid}
    client.close()
    os.killpg(p.pid, signal.SIGINT)
    try:
        p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
    out.close()
    if os.environ.get("CA_OFFLINE_KEEP") != "1":
        shutil.rmtree(run, ignore_errors=True)


def _attempts(s) -> list[str]:
    return s["log"].read_text().splitlines() if s["log"].exists() else []


def test_listens_on_loopback_only(server):
    if not shutil.which("lsof"):
        pytest.skip("lsof not available")
    r = subprocess.run(["lsof", "-nP", f"-iTCP:{PORT}", "-sTCP:LISTEN"], capture_output=True, text=True)
    names = re.findall(r"TCP (\S+) \(LISTEN\)", r.stdout)
    assert names and all(n == f"127.0.0.1:{PORT}" for n in names), r.stdout


def test_front_end_and_its_files_are_served_offline(server):
    c = server["client"]
    html = c.get("/").text
    refs = re.findall(r'(?:src|href)="([^"]+)"', html)
    assert refs and all(not re.match(r"^(https?:)?//", x) for x in refs), refs
    for ref in refs:
        if ref.startswith("data:"):
            continue
        assert c.get("/" + ref.lstrip("/")).status_code == 200, ref
    assert c.get("/css/fonts.css").status_code == 200


def test_a_clip_is_processed_and_read_with_the_network_blocked(server):
    c = server["client"]
    assert c.put("/api/settings", json={"sex": "male"}).status_code == 200
    with open(server["cut"], "rb") as f:
        r = c.post("/api/clips", files={"file": ("cut12.MOV", f, "video/quicktime")})
    assert r.status_code == 202, r.text
    cid = r.json()["id"]
    deadline = time.time() + 1200
    while time.time() < deadline:
        d = c.get(f"/api/clips/{cid}").json()
        if d["clip"]["state"] in ("done", "failed"):
            break
        time.sleep(3)
    assert d["clip"]["state"] == "done", d["clip"].get("failure")
    assert d["measures"] and any(m["value"] is not None for m in d["measures"])
    for path in ("frames", "reliability", "climb-window", "export/csv", "thumb", "video"):
        assert c.get(f"/api/clips/{cid}/{path}").status_code == 200, path
    pdf = c.get(f"/api/clips/{cid}/export/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    for path in ("/api/catalogue", "/api/version", "/api/storage"):
        assert c.get(path).status_code == 200, path
    pose_log = (server["run"] / "data/clips" / cid / "work/pose.log")
    if pose_log.exists():
        assert "huggingface.co" not in pose_log.read_text()


def test_nothing_tried_to_reach_the_network(server):
    attempts = _attempts(server)
    assert attempts == [], "network attempts:\n" + "\n".join(attempts)
