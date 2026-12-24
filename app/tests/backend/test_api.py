"""Back-end tests (B7): every endpoint, clean failure, warnings that do not block, deletion, restart, CSV export.
All clips here are synthetic fixtures (source "synthetic"). Run: ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend"""
from __future__ import annotations

import csv
import io
import json
import threading

from conftest import upload, wait_state
from app.backend import paths, run_clip, server


def set_sex(client, sex="male"):
    r = client.put("/api/settings", json={"sex": sex})
    assert r.status_code == 200
    return r


def done_clip(client, video_file, **kw) -> str:
    set_sex(client)
    r = upload(client, video_file, **kw)
    assert r.status_code == 202
    cid = r.json()["id"]
    assert wait_state(client, cid)["state"] == "done"
    return cid


# ---------------------------------------------------------------- settings and upload gate
def test_settings_default_and_set(client):
    assert client.get("/api/settings").json() == {"schema_version": "0.1", "sex": None}
    assert set_sex(client, "female").json()["sex"] == "female"
    assert client.get("/api/settings").json()["sex"] == "female"
    bad = client.put("/api/settings", json={"sex": "x"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "bad_request"


def test_upload_without_sex_is_409(client, video_file):
    r = upload(client, video_file)
    assert r.status_code == 409
    assert r.json() == {"error": {"code": "sex_required", "message": "Set sex in Settings before uploading a clip."}}
    assert client.get("/api/clips").json() == []
    assert not any((client.data_dir / "clips").iterdir())


# ---------------------------------------------------------------- the main path and every read endpoint
def test_full_path_and_files(client, video_file):
    cid = done_clip(client, video_file)
    d = client.data_dir / "clips" / cid
    for name in ("clip.json", "checks.json", "measures.json", "frames.csv", "thumb.jpg", "play.mp4"):
        assert (d / name).exists(), name
    assert next(d.glob("original.*")).read_bytes() == video_file.read_bytes()

    clip = client.get(f"/api/clips/{cid}").json()
    c = clip["clip"]
    assert c["source"] == "synthetic" and c["state"] == "done" and c["stage"] is None and c["progress"] == 1.0
    assert [s["status"] for s in c["stages"]] == ["done", "done", "done", "done", "skipped"]
    assert c["video"]["coordinate_space"] == "upright_pixels" and c["video"]["width"] == 160 and c["video"]["height"] == 240
    assert c["settings_used"]["sex"] == "male" and c["settings_used"]["threshold_z"] == 1.0
    assert c["settings_used"]["pelvis_plateau"] == {"displacement_torso": 0.35, "min_duration_s": 3.0}
    assert c["settings_used"]["tier2_mirror"] is False
    assert {"pose", "measures"} <= set(c["timings_s"])
    assert [x["id"] for x in clip["checks"]] == ["climber_found", "second_person", "empty_wall_start", "camera_motion"]
    cam = clip["checks"][3]
    assert cam["result"] == "info" and cam["value"] == round(1.5 / 240, 4)   # net drift 1.5 px on a 240 px frame: below the cut-off
    assert clip["measures"] and all(m["status"] in ("exploratory", "not_available") for m in clip["measures"])
    assert all(m["status"] == "exploratory" for m in clip["measures"] if m["value"] is not None)

    lst = client.get("/api/clips").json()
    assert len(lst) == 1 and lst[0]["id"] == cid and lst[0]["state"] == "done" and lst[0]["warnings_count"] == 0
    assert lst[0]["thumb_url"] == f"/api/clips/{cid}/thumb" and lst[0]["duration_s"] == 6.0

    fr = client.get(f"/api/clips/{cid}/frames").json()
    assert fr["n_frames"] == 60 and fr["fps"] == 10.0
    assert list(fr["columns"])[:8] == ["frame_idx", "t_s", "climber_found", "n_person_boxes", "box_x1", "box_y1", "box_x2", "box_y2"]
    assert len(fr["columns"]["com_x"]) == 60 and set(fr["columns"]["state"]) <= {"immobility", "postural_regulation",
                                                                                "hold_interaction", "traction", "unknown"}
    assert fr["columns"]["nose_tier"][0] == 0 and fr["columns"]["left_hip_tier"][0] == 0
    assert client.get(f"/api/clips/{cid}/frames?format=csv").content == (d / "frames.csv").read_bytes()

    assert client.get(f"/api/clips/{cid}/thumb").headers["content-type"] == "image/jpeg"
    v = client.get(f"/api/clips/{cid}/video")
    assert v.status_code == 200 and v.headers["content-type"] == "video/mp4" and v.headers["accept-ranges"] == "bytes"
    rng = client.get(f"/api/clips/{cid}/video", headers={"Range": "bytes=0-99"})
    assert rng.status_code == 206 and len(rng.content) == 100 and rng.headers["content-range"].startswith("bytes 0-99/")
    s = client.get("/api/storage").json()
    assert s["used_bytes"] == s["videos_bytes"] + s["results_bytes"] and s["videos_bytes"] > 0 and s["results_bytes"] > 0


def test_csv_export_is_byte_identical(client, video_file):
    """B6: the downloaded CSV is byte-identical to frames.csv."""
    cid = done_clip(client, video_file, filename="IMG_9999.MOV")
    r = client.get(f"/api/clips/{cid}/export/csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"] and "IMG_9999_frames.csv" in r.headers["content-disposition"]
    assert r.content == (client.data_dir / "clips" / cid / "frames.csv").read_bytes()
    header = next(csv.reader(io.StringIO(r.text)))
    assert header == run_clip.frames_columns() and len(header) == 8 + 17 * 4 + 2 + 2 + 1 + 3 + 1


def test_not_ready_and_unimplemented_and_unknown(client, video_file, fake_stages):
    set_sex(client)
    assert client.get("/api/clips/c_00000000").status_code == 404
    assert client.get("/api/clips/not-an-id").json()["error"]["code"] == "not_found"
    assert client.get("/api/nothing").json()["error"]["code"] == "not_found"
    cid = done_clip(client, video_file)
    assert client.get(f"/api/clips/{cid}/export/pdf").status_code == 501
    assert client.get("/api/clips/c_00000000/export/pdf").status_code == 404


# ---------------------------------------------------------------- failure and warnings
def test_unreadable_file_fails_cleanly(client, video_file):
    set_sex(client)
    r = upload(client, video_file, filename="broken.mov", content=b"this is not a video at all")
    assert r.status_code == 202
    c = wait_state(client, r.json()["id"])
    assert c["state"] == "failed" and c["failure"] == {"stage": "checks", "message": "The file could not be read."}
    assert [s["status"] for s in c["stages"]] == ["done", "failed", "wait", "wait", "skipped"]
    got = client.get(f"/api/clips/{c['id']}").json()
    assert got["measures"] is None
    assert client.get(f"/api/clips/{c['id']}/frames").status_code == 409
    # the service still works afterwards
    cid = upload(client, video_file).json()["id"]
    assert wait_state(client, cid)["state"] == "done"


def test_empty_file_fails_cleanly(client, video_file):
    set_sex(client)
    c = wait_state(client, upload(client, video_file, filename="empty.mov", content=b"").json()["id"])
    assert c["state"] == "failed" and c["failure"]["message"] == "The file could not be read."


def test_no_climber_finishes_with_warning(client, video_file, fake_stages):
    fake_stages["mode"] = "none"
    cid = done_clip(client, video_file)
    got = client.get(f"/api/clips/{cid}").json()
    checks = {c["id"]: c for c in got["checks"]}
    assert checks["climber_found"]["result"] == "warn" and checks["climber_found"]["value"] == 0.0
    assert all(m["value"] is None and m["status"] == "not_available" for m in got["measures"])
    fr = client.get(f"/api/clips/{cid}/frames").json()["columns"]
    assert set(fr["climber_found"]) == {0} and set(fr["state"]) == {"unknown"} and set(fr["com_x"]) == {None}
    assert client.get("/api/clips").json()[0]["warnings_count"] >= 1


def test_second_person_rejected_box_is_a_warning(client, video_file, fake_stages):
    fake_stages["mode"] = "second_rejected"
    cid = done_clip(client, video_file)
    checks = {c["id"]: c for c in client.get(f"/api/clips/{cid}").json()["checks"]}
    assert checks["second_person"]["result"] == "warn" and "1 frame " in checks["second_person"]["detail"]
    assert checks["climber_found"]["result"] == "info"


def test_second_person_unused_boxes_without_a_lock_row_is_info(client, video_file, fake_stages):
    fake_stages["mode"] = "second"                 # 10 frames with an unused detection, empty lock log
    cid = done_clip(client, video_file)
    c = {c["id"]: c for c in client.get(f"/api/clips/{cid}").json()["checks"]}["second_person"]
    assert c["result"] == "info" and "Other people may be in frame. The climber was tracked without ambiguity." in c["detail"]
    assert c["value"] == round(10 / 60, 4)
    assert client.get("/api/clips").json()[0]["warnings_count"] == 0


def test_second_person_check_unit():
    import numpy as np
    base = {"n_frames": 100, "found": np.ones(100, bool)}
    many = {**base, "n_boxes": np.full(100, 3), "lock_rows": 0}
    assert run_clip.second_person_check(many)["result"] == "info"                      # empty log, many unused boxes
    assert run_clip.second_person_check({**many, "lock_rows": 1})["result"] == "warn"   # one rejected row
    assert run_clip.second_person_check({**base, "n_boxes": np.ones(100, int), "lock_rows": 0})["result"] == "ok"
    assert run_clip.second_person_check({**base, "n_boxes": np.ones(100, int)})["result"] == "ok"


def test_camera_motion_check_cutoff_from_recorded_numbers():
    cutoff = json.loads((paths.CONFIG_DIR / "checks.json").read_text())
    assert cutoff["camera_motion_warn_net_drift_frac_of_height"] == 0.10 and cutoff["provisional"] is True
    assert "px_per_frame" not in json.dumps(cutoff)
    frac = cutoff["camera_motion_warn_net_drift_frac_of_height"]
    got = [run_clip.camera_motion_check({"median_step_px_per_frame": 0.1, "net_drift_px": d, "n_pairs_valid": 9, "n_pairs": 9}, frac, 1920)["result"]
           for d in (14.6, 39.2, 56.8, 49.6, 708.6)]
    assert got == ["info", "info", "info", "info", "warn"]
    r = run_clip.camera_motion_check({"median_step_px_per_frame": 0.1, "net_drift_px": 192.0, "n_pairs_valid": 9, "n_pairs": 9}, frac, 1920)
    assert r["result"] == "warn"                                                       # exactly 10% warns (at least)
    assert "net drift 14.6 px" in run_clip.camera_motion_check({"median_step_px_per_frame": 0.1, "net_drift_px": 14.6, "n_pairs_valid": 9, "n_pairs": 9}, frac, 1920)["detail"]
    assert run_clip.camera_motion_check({"error": "x"}, frac, 1920)["result"] == "unknown"


def test_no_empty_wall_is_a_warning_and_unknown_scan_does_not_block(client, video_file, fake_stages):
    fake_stages["empty_wall"] = {"first_free_frame": None, "frames_scanned": 300, "max_scan": 300}
    cid = done_clip(client, video_file)
    assert {c["id"]: c for c in client.get(f"/api/clips/{cid}").json()["checks"]}["empty_wall_start"]["result"] == "warn"
    fake_stages["empty_wall"] = {"error": "RuntimeError: scan could not run"}
    cid2 = upload(client, video_file).json()["id"]
    assert wait_state(client, cid2)["state"] == "done"
    assert {c["id"]: c for c in client.get(f"/api/clips/{cid2}").json()["checks"]}["empty_wall_start"]["result"] == "unknown"


def test_pose_failure_and_retry(client, video_file, fake_stages):
    set_sex(client)
    fake_stages["fail_pose"] = True
    cid = upload(client, video_file).json()["id"]
    c = wait_state(client, cid)
    assert c["state"] == "failed" and c["failure"]["stage"] == "pose"
    assert client.post(f"/api/clips/c_00000000/retry").status_code == 404
    fake_stages["fail_pose"] = False
    assert client.post(f"/api/clips/{cid}/retry").status_code == 202
    assert wait_state(client, cid)["state"] == "done"
    assert client.post(f"/api/clips/{cid}/retry").json()["error"]["code"] == "not_failed"


# ---------------------------------------------------------------- patch, routes, compare
def test_patch_routes_and_compare(client, video_file):
    a, b = done_clip(client, video_file), None
    b = upload(client, video_file).json()["id"]
    wait_state(client, b)
    r = client.post("/api/routes", json={"name": "[Route name]", "grade": 3})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post("/api/routes", json={"name": "x", "grade": 16}).status_code == 400
    assert client.post("/api/routes", json={"name": "  "}).status_code == 400
    assert client.post("/api/routes", json={"name": "no grade"}).json()["grade"] is None
    assert client.patch(f"/api/clips/{a}", json={"route_id": rid, "outcome": "topped", "note": "felt ok"}).json()["attempt"] == {
        "route_id": rid, "outcome": "topped", "note": "felt ok"}
    client.patch(f"/api/clips/{b}", json={"route_id": rid})
    assert client.patch(f"/api/clips/{a}", json={"outcome": "flashed"}).status_code == 400
    assert client.patch(f"/api/clips/{a}", json={"route_id": "r_ffffffff"}).status_code == 404
    assert client.patch(f"/api/clips/{a}", json={}).status_code == 400
    routes = {x["id"]: x for x in client.get("/api/routes").json()}
    assert sorted(routes[rid]["clip_ids"]) == sorted([a, b])
    assert client.patch(f"/api/routes/{rid}", json={"name": "Renamed", "grade": None}).json()["name"] == "Renamed"
    assert client.patch(f"/api/routes/{rid}", json={"grade": 99}).status_code == 400
    lst = {c["id"]: c for c in client.get("/api/clips").json()}
    assert lst[a]["route_id"] == rid and lst[a]["outcome"] == "topped"

    cmp_ = client.get(f"/api/routes/{rid}/compare?clips={a},{b}").json()
    assert cmp_["warning"] == "Camera position was not checked. Compare with care."
    assert set(cmp_) == {"warning", "clips"}
    assert [c["id"] for c in cmp_["clips"]] == [a, b] and cmp_["clips"][0]["measures"]
    assert set(cmp_["clips"][0]) == {"id", "label", "outcome", "measures"} and cmp_["clips"][0]["outcome"] == "topped"
    assert set(cmp_["clips"][0]["measures"][0]) == {"id", "label", "value", "unit", "status"}
    assert client.get(f"/api/routes/{rid}/compare?clips=c_00000000").status_code == 404
    assert client.get(f"/api/routes/{rid}/compare").status_code == 400

    assert client.delete(f"/api/routes/{rid}").status_code == 204
    assert client.get(f"/api/clips/{a}").json()["clip"]["attempt"]["route_id"] is None
    assert client.delete(f"/api/routes/{rid}").status_code == 404


# ---------------------------------------------------------------- deletion leaves nothing
def test_delete_one_leaves_no_files(client, video_file):
    a, b = done_clip(client, video_file), None
    b = upload(client, video_file).json()["id"]
    wait_state(client, b)
    rid = client.post("/api/routes", json={"name": "r"}).json()["id"]
    client.patch(f"/api/clips/{a}", json={"route_id": rid})
    assert client.delete(f"/api/clips/{a}").status_code == 204
    assert not (client.data_dir / "clips" / a).exists()
    assert client.get(f"/api/clips/{a}").status_code == 404
    assert [c["id"] for c in client.get("/api/clips").json()] == [b]
    assert client.get("/api/routes").json()[0]["clip_ids"] == []
    leftovers = [p for p in client.data_dir.rglob("*") if a in str(p)]
    assert leftovers == []
    assert client.delete(f"/api/clips/{a}").status_code == 404


def test_delete_all_leaves_no_files(client, video_file):
    done_clip(client, video_file)
    upload(client, video_file)
    client.post("/api/routes", json={"name": "r"})
    assert client.delete("/api/clips").json()["error"]["code"] == "confirm_required"
    assert client.delete("/api/clips?confirm=nope").status_code == 400
    # wait for the second job so that no clip is running
    import time
    while client.app_.state.jobs.busy() or client.app_.state.jobs.queue:
        time.sleep(0.05)
    assert client.delete("/api/clips?confirm=delete-all").status_code == 204
    assert client.get("/api/clips").json() == [] and client.get("/api/routes").json() == []
    files = [p for p in client.data_dir.rglob("*") if p.is_file()]
    assert sorted(p.name for p in files) == ["routes.json", "settings.json"]
    assert client.get("/api/settings").json()["sex"] == "male"          # settings are kept
    assert client.get("/api/storage").json()["videos_bytes"] == 0


# ---------------------------------------------------------------- queue and restart
def test_one_job_at_a_time(data_dir, video_file, fake_stages):
    from fastapi.testclient import TestClient
    fake_stages["delay"] = 0.6
    seen = {"max": 0, "now": 0}
    lock = threading.Lock()
    real = run_clip.process_clip

    def counting(*a, **k):
        with lock:
            seen["now"] += 1
            seen["max"] = max(seen["max"], seen["now"])
        try:
            return real(*a, **k)
        finally:
            with lock:
                seen["now"] -= 1

    app = server.create_app(data_dir=data_dir, run_fn=counting, source_label="synthetic")
    with TestClient(app) as c:
        set_sex(c)
        ids = [upload(c, video_file).json()["id"] for _ in range(3)]
        states = {c.get(f"/api/clips/{i}").json()["clip"]["state"] for i in ids}
        assert "queued" in states or "running" in states
        for i in ids:
            assert wait_state(c, i, timeout=120)["state"] == "done"
    assert seen["max"] == 1


def test_job_survives_restart_as_failed(data_dir, video_file, fake_stages):
    """A job left running when the server stops becomes failed 'Interrupted. Retry.' at the next start; a queued one is queued again."""
    from fastapi.testclient import TestClient
    gate, started = threading.Event(), threading.Event()

    calls = []

    def blocking(video, out_dir, sex, **kw):
        # start like process_clip (running, stage pose) and then hang, as a killed server would leave it.
        # Only the first clip is touched: the first service never runs the queued one (it is "killed").
        calls.append(kw["clip_id"])
        if len(calls) > 1:
            return
        clip = run_clip.new_record(kw["clip_id"], kw["original_filename"], kw["source"])
        clip["settings_used"] = {"sex": sex}
        rec = run_clip.Recorder(out_dir, clip)
        rec.begin("uploaded"); rec.done("uploaded", 0.1); rec.begin("pose")
        started.set()
        gate.wait(30)

    app1 = server.create_app(data_dir=data_dir, run_fn=blocking, source_label="synthetic")
    with TestClient(app1) as c1:
        set_sex(c1)
        first = upload(c1, video_file).json()["id"]
        assert started.wait(10)
        second = upload(c1, video_file).json()["id"]
        assert c1.get(f"/api/clips/{first}").json()["clip"]["state"] == "running"
        assert c1.get(f"/api/clips/{second}").json()["clip"]["state"] == "queued"
        # a second service on the same folder starts while the first is "killed" (its worker is blocked)
        app2 = server.create_app(data_dir=data_dir, source_label="synthetic", start_worker=False)
        with TestClient(app2) as c2:
            a = c2.get(f"/api/clips/{first}").json()["clip"]
            assert a["state"] == "failed" and a["failure"] == {"stage": "pose", "message": "Interrupted. Retry."}
            assert [s["status"] for s in a["stages"]] == ["done", "wait", "failed", "wait", "skipped"]
            assert c2.get(f"/api/clips/{second}").json()["clip"]["state"] == "queued"
            assert list(app2.state.jobs.queue) == [second]
        gate.set()
    # and a retry of the interrupted clip works with the real chain
    with TestClient(server.create_app(data_dir=data_dir, source_label="synthetic")) as c3:
        assert c3.post(f"/api/clips/{first}/retry").status_code == 202
        assert wait_state(c3, first, timeout=120)["state"] == "done"
        assert wait_state(c3, second, timeout=120)["state"] == "done"      # the clip that was only queued runs too


def test_delete_refused_while_running(data_dir, video_file, fake_stages):
    from fastapi.testclient import TestClient
    gate, started = threading.Event(), threading.Event()

    def blocking(video, out_dir, sex, **kw):
        started.set()
        gate.wait(30)

    with TestClient(server.create_app(data_dir=data_dir, run_fn=blocking, source_label="synthetic")) as c:
        set_sex(c)
        cid = upload(c, video_file).json()["id"]
        assert started.wait(10)
        assert c.delete(f"/api/clips/{cid}").json()["error"]["code"] == "job_running"
        assert c.delete("/api/clips?confirm=delete-all").json()["error"]["code"] == "job_running"
        gate.set()


# ---------------------------------------------------------------- overlay export (B9)
def test_overlay_export(client, video_file):
    import subprocess
    import cv2
    import numpy as np
    cid = done_clip(client, video_file)
    d = client.data_dir / "clips" / cid
    assert not (d / "exports" / "overlay.mp4").exists()                 # made on request only
    r = client.get(f"/api/clips/{cid}/export/overlay")
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4" and "_overlay.mp4" in r.headers["content-disposition"]
    out = d / "exports" / "overlay.mp4"
    assert r.content == out.read_bytes()
    probe = lambda f: subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                                      "stream=codec_name,width,height,nb_read_frames", "-of", "csv=p=0", str(f)],
                                     capture_output=True, text=True).stdout.strip()
    assert probe(out).startswith("h264,160,240,60") and probe(d / "play.mp4").startswith("h264,160,240,60")
    # the skeleton is really drawn: the overlay frame differs from the play frame, near a joint
    a, b = cv2.VideoCapture(str(d / "play.mp4")), cv2.VideoCapture(str(out))
    a.set(cv2.CAP_PROP_POS_FRAMES, 30); b.set(cv2.CAP_PROP_POS_FRAMES, 30)
    fa, fb = a.read()[1], b.read()[1]
    diff = np.abs(fa.astype(int) - fb.astype(int)).sum(axis=2) > 60
    assert diff.sum() > 50
    fr = client.get(f"/api/clips/{cid}/frames").json()["columns"]
    x, y = int(fr["left_hip_x"][30]), int(fr["left_hip_y"][30])
    assert diff[max(0, y - 6):y + 7, max(0, x - 6):x + 7].any()
    assert client.get("/api/clips/c_00000000/export/overlay").status_code == 404


def test_overlay_needs_a_finished_clip(client, video_file):
    set_sex(client)
    cid = wait_state(client, upload(client, video_file, filename="broken.mov", content=b"nope").json()["id"])["id"]
    assert client.get(f"/api/clips/{cid}/export/overlay").json()["error"]["code"] == "not_ready"


def test_catalogue_endpoint(client):
    c = client.get("/api/catalogue").json()
    assert c["draft"] is True
    assert [t["id"] for t in c["tags"]] == ["available", "exploratory", "reference", "not_available"]
    labels = json.loads((paths.CONFIG_DIR / "measure_labels.json").read_text())
    assert [m["id"] for m in c["measures"]] == [k for k in labels if not k.startswith("_")]      # one entry per measure
    for m in c["measures"]:
        assert set(m) == {"id", "label", "unit", "status", "shows", "cannot_say", "decision_refs"}   # status: contract 0.1.2
        assert m["status"] in ("available", "exploratory", "reference", "not_available")
        assert m["shows"].strip() and m["cannot_say"].strip() and m["decision_refs"]
        assert m["label"] == labels[m["id"]]["label"] and m["unit"] == labels[m["id"]]["unit"]


def test_measure_status_comes_from_the_catalogue(monkeypatch, tmp_path):
    """Contract 0.1.2: the status tag of a measure is its catalogue entry's 'status' (measure_status.json is gone)."""
    assert not (paths.CONFIG_DIR / "measure_status.json").exists()
    cat = json.loads((paths.CONFIG_DIR / "measure_catalogue.json").read_text())
    cat["measures"][0]["status"] = "reference"
    (tmp_path / "measure_catalogue.json").write_text(json.dumps(cat))
    (tmp_path / "measure_labels.json").write_text((paths.CONFIG_DIR / "measure_labels.json").read_text())
    monkeypatch.setattr(paths, "CONFIG_DIR", tmp_path)
    rows = run_clip.build_measures({"fraction_of_known": {"immobility": 0.5}}, None, None, {})
    first = next(r for r in rows if r["id"] == cat["measures"][0]["id"])
    assert first["status"] == "reference"
