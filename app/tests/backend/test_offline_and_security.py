"""Job 9 (DECISIONS.md D-100): offline running (missing model files give a plain error, never a download) and the
local-server checks (Host and Origin; no cross-origin headers; loopback only). Synthetic, no model, no network.
The full offline run with the real model is app/tests/offline/."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import LOCAL, upload, wait_state
from app.backend import local_only, offline, paths, run_clip

APP = Path(__file__).resolve().parents[2]
PORT_HOST = "127.0.0.1:8766"
OWN = "http://127.0.0.1:8766"


# ---------------------------------------------------------------- offline: switches and missing files

def test_offline_switches_cover_both_model_libraries():
    env = offline.env({})
    assert env["HF_HUB_OFFLINE"] == "1" and env["TRANSFORMERS_OFFLINE"] == "1" and env["HF_HUB_DISABLE_TELEMETRY"] == "1"
    assert env["YOLO_OFFLINE"] == "1" and env["YOLO_AUTOINSTALL"] == "false"
    start = (APP / "start.sh").read_text()
    assert all(f"{k}={v}" in start for k, v in offline.OFFLINE_ENV.items()), "start.sh exports the same switches"


def test_missing_cached_pose_model_is_named_and_nothing_is_started(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "empty_cache"))
    monkeypatch.setattr(offline, "POSE_WEIGHTS", tmp_path / "w.pt")
    (tmp_path / "w.pt").write_bytes(b"x")
    started = []
    monkeypatch.setattr(run_clip.cancel, "popen", lambda *a, **k: started.append(a))
    with pytest.raises(run_clip.StageError) as e:
        run_clip.run_pose(tmp_path / "v.mov", tmp_path / "work", 10)
    assert "ViTPose" in e.value.message and "never downloads" in e.value.message and str(tmp_path / "empty_cache") in e.value.message
    assert started == [], "no pose process starts when a model file is missing"


def test_missing_pose_weights_keep_their_message(tmp_path, monkeypatch):
    monkeypatch.setattr(offline, "POSE_WEIGHTS", tmp_path / "missing.pt")
    assert offline.pose_model_problem() == offline.POSE_WEIGHTS_MISSING
    assert "validation/weights/yolov8l-pose.pt" in offline.POSE_WEIGHTS_MISSING


def test_complete_cache_snapshot_is_found(tmp_path, monkeypatch):
    root = tmp_path / "hub" / "models--usyd-community--vitpose-plus-large"
    (root / "refs").mkdir(parents=True)
    (root / "refs" / "main").write_text("abc\n")
    snap = root / "snapshots" / "abc"
    snap.mkdir(parents=True)
    for f in ("config.json", "preprocessor_config.json"):
        (snap / f).write_text("{}")
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    assert offline.vitpose_snapshot() is None, "no weights file yet"
    (snap / "model.safetensors").write_bytes(b"x")
    assert offline.vitpose_snapshot() == snap


def test_missing_hold_checkpoint_is_named_not_downloaded(tmp_path, monkeypatch):
    from app.backend import holds_route
    monkeypatch.setattr(holds_route, "config", lambda: {"detector_checkpoint": "no/such/best.pt"})
    called = []
    monkeypatch.setattr(run_clip, "_helper", lambda *a: called.append(a) or {})
    res = holds_route.layout(tmp_path / "v.mov", __import__("numpy").zeros((1, 4)), None, tmp_path)
    assert "missing" in res["error"] and "no/such/best.pt" in res["error"] and called == []


def test_every_subprocess_of_a_job_gets_the_switches(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, **kw):
        seen["env"] = kw.get("env")
        return run_clip.subprocess.CompletedProcess(cmd, 0, '{"ok": true}\n', "")
    monkeypatch.setattr(run_clip, "_run", fake_run)
    run_clip._helper("scan_empty_wall.py", ["x"])
    assert seen["env"] and all(seen["env"][k] == v for k, v in offline.OFFLINE_ENV.items())


# ---------------------------------------------------------------- local server: Host and Origin

def test_allowed_local_requests(client):
    assert client.get("/api/settings", headers={"Host": PORT_HOST, "Origin": OWN}).status_code == 200
    assert client.get("/api/settings", headers={"Host": "localhost:8766", "Origin": "http://localhost:8766"}).status_code == 200
    r = client.post("/api/routes", json={"name": "R"}, headers={"Host": PORT_HOST, "Origin": OWN, "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 201


def test_no_origin_still_works_for_navigation_and_own_tools(client):
    assert client.get("/", headers={"Host": PORT_HOST}).status_code == 200                       # typing the address
    assert client.get("/", headers={"Host": PORT_HOST, "Sec-Fetch-Site": "none", "Sec-Fetch-Mode": "navigate"}).status_code == 200
    # a link to the app from another page opens it (a top-level visit carries no Origin)
    assert client.get("/", headers={"Host": PORT_HOST, "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"}).status_code == 200
    assert client.post("/api/routes", json={"name": "curl"}).status_code == 201                  # curl, scripts, the tests


@pytest.mark.parametrize("origin", ["http://evil.example", "null", "http://127.0.0.1:3000", "https://127.0.0.1:8766", "http://localhost:8766"])
def test_wrong_origin_is_refused_for_writes_uploads_and_deletes(client, video_file, origin):
    client.put("/api/settings", json={"sex": "male"})
    h = {"Host": PORT_HOST, "Origin": origin}
    r = client.post("/api/routes", json={"name": "from another site"}, headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_origin"
    assert client.get("/api/routes").json() == []
    with open(video_file, "rb") as f:
        up = client.post("/api/clips", files={"file": ("x.mp4", f, "video/mp4")}, headers=h)
    assert up.status_code == 403
    assert not (client.data_dir / "clips").exists() or list((client.data_dir / "clips").iterdir()) == []
    assert client.delete("/api/clips?confirm=delete-all", headers=h).status_code == 403
    assert client.put("/api/settings", json={"sex": "female"}, headers=h).status_code == 403
    assert client.get("/api/settings").json()["sex"] == "male"
    assert client.get("/api/clips", headers=h).status_code == 403                                # reads too


def test_delete_of_a_clip_from_another_site_keeps_it(client, video_file):
    client.put("/api/settings", json={"sex": "male"})
    cid = upload(client, video_file).json()["id"]
    wait_state(client, cid)
    r = client.delete(f"/api/clips/{cid}", headers={"Host": PORT_HOST, "Origin": "http://evil.example"})
    assert r.status_code == 403 and (client.data_dir / "clips" / cid).exists()


def test_cross_site_fetch_without_origin_is_refused(client):
    for site in ("cross-site", "same-site"):
        r = client.post("/api/routes", json={"name": "x"}, headers={"Host": PORT_HOST, "Sec-Fetch-Site": site, "Sec-Fetch-Mode": "no-cors"})
        assert r.status_code == 403, site
        assert client.get("/api/clips", headers={"Host": PORT_HOST, "Sec-Fetch-Site": site, "Sec-Fetch-Mode": "cors"}).status_code == 403


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8766", "192.168.1.5:8766", "0.0.0.0:8766", "127.0.0.1.nip.io:8766"])
def test_wrong_host_is_refused(client, host):
    for method, path in (("GET", "/"), ("GET", "/api/settings"), ("POST", "/api/routes"), ("DELETE", "/api/clips?confirm=delete-all")):
        r = client.request(method, path, headers={"Host": host}, json={"name": "x"} if method == "POST" else None)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_host", (method, path)
    # a rebinding name with its own matching Origin is still refused
    assert client.get("/api/settings", headers={"Host": host, "Origin": f"http://{host}"}).status_code == 403


def test_host_name_parsing():
    assert local_only.host_name("127.0.0.1:8766") == "127.0.0.1" and local_only.host_name("LOCALHOST") == "localhost"
    assert local_only.host_name("[::1]:80") == "::1" and local_only.host_name("") is None


def test_no_cross_origin_headers_anywhere(client):
    for h in ({"Host": PORT_HOST, "Origin": OWN}, {"Host": PORT_HOST, "Origin": "http://evil.example"}):
        for method, path in (("GET", "/api/settings"), ("OPTIONS", "/api/clips"), ("GET", "/")):
            r = client.request(method, path, headers={**h, "Access-Control-Request-Method": "DELETE"})
            assert not any(k.lower().startswith("access-control-") for k in r.headers), (method, path, dict(r.headers))
    src = "\n".join(p.read_text() for p in (APP / "backend").rglob("*.py"))
    assert not re.search(r"CORSMiddleware|allow_origins|Access-Control-Allow-Origin", src), "no cross-origin setting in the back end"


def test_server_binds_loopback_only():
    start = (APP / "start.sh").read_text()
    assert "--host 127.0.0.1" in start
    assert 'host="127.0.0.1"' in (APP / "backend/server.py").read_text()
    for f in [APP / "start.sh", *(APP / "backend").rglob("*.py")]:
        assert "0.0.0.0" not in f.read_text(), f


def test_test_clients_use_the_local_name():
    assert LOCAL == "http://127.0.0.1"
