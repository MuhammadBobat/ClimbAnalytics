"""Back-end tests (B7): every endpoint, clean failure, warnings that do not block, deletion, restart, CSV export.
All clips here are synthetic fixtures (source "synthetic"). Run: ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend"""
from __future__ import annotations

import csv
import io
import json
import threading

from conftest import LOCAL, upload, wait_state
from app.backend import jobs as jobs_mod, paths, run_clip, server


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
    assert [x["id"] for x in clip["checks"]] == ["climber_found", "second_person", "empty_wall_start", "camera_motion",
                                                 "upright", "frame_rate", "picture_size", "clip_length", "climber_size"]
    # input warnings (0.3.0): the synthetic clip is 10 fps and 160 px wide, so exactly those two warn; never blocking
    iw = {x["id"]: x for x in clip["checks"][4:]}
    assert {k: v["result"] for k, v in iw.items()} == {"upright": "ok", "frame_rate": "warn", "picture_size": "warn",
                                                     "clip_length": "ok", "climber_size": "ok"}
    assert iw["frame_rate"]["value"] == 10 and iw["picture_size"]["value"] == 160 and abs(iw["upright"]["value"]) < 1
    cam = clip["checks"][3]
    assert cam["result"] == "info" and cam["value"] == round(1.5 / 240, 4)   # net drift 1.5 px on a 240 px frame: below the cut-off
    assert clip["measures"] and all(m["status"] in ("exploratory", "not_available") for m in clip["measures"])
    assert all(m["status"] == "exploratory" for m in clip["measures"] if m["value"] is not None)

    lst = client.get("/api/clips").json()
    assert len(lst) == 1 and lst[0]["id"] == cid and lst[0]["state"] == "done" and lst[0]["warnings_count"] == 2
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
    """B6: the downloaded CSV is byte-identical to frames.csv, except one header name: since the tips follow-up (OD-41) the
    `plateau` column is exported as `hips_still_spans` while the pause measure is checked. Every row is unchanged."""
    cid = done_clip(client, video_file, filename="IMG_9999.MOV")
    r = client.get(f"/api/clips/{cid}/export/csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"] and "IMG_9999_frames.csv" in r.headers["content-disposition"]
    disk = (client.data_dir / "clips" / cid / "frames.csv").read_bytes()
    assert r.content.split(b"\n", 1)[1] == disk.split(b"\n", 1)[1], "every row byte-identical"
    header = next(csv.reader(io.StringIO(r.text)))
    assert header == ["hips_still_spans" if c == "plateau" else c for c in run_clip.frames_columns()]
    assert len(header) == 8 + 17 * 4 + 2 + 2 + 1 + 3 + 1


def test_not_ready_and_unimplemented_and_unknown(client, video_file, fake_stages):
    set_sex(client)
    assert client.get("/api/clips/c_00000000").status_code == 404
    assert client.get("/api/clips/not-an-id").json()["error"]["code"] == "not_found"
    assert client.get("/api/nothing").json()["error"]["code"] == "not_found"
    cid = done_clip(client, video_file)
    assert client.get(f"/api/clips/{cid}/export/pdf").status_code == 200     # built in overnight phase 5 (was 501)
    assert client.get("/api/clips/c_00000000/export/pdf").status_code == 404


# ---------------------------------------------------------------- failure and warnings
def test_unreadable_file_fails_cleanly(client, video_file):
    set_sex(client)
    r = upload(client, video_file, filename="broken.mov", content=b"this is not a video at all")
    assert r.status_code == 202
    c = wait_state(client, r.json()["id"])
    assert c["state"] == "failed" and c["failure"] == {"stage": "checks", "message": run_clip.UNREADABLE}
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
    assert c["state"] == "failed" and c["failure"]["message"] == run_clip.UNREADABLE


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
    assert client.get("/api/clips").json()[0]["warnings_count"] == 2     # info is not a warning; the 2 are frame rate and size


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
    assert set(cmp_) == {"warning", "clips", "comparison", "recording", "caution"}   # 0.4.0: 'comparison' for exactly two distinct clips; 0.10.0: 'recording' (D-101); 0.11.0: 'caution' (D-102)
    assert cmp_["comparison"]["always"][0].startswith("Repeating a route changes these numbers on its own")
    assert [c["id"] for c in cmp_["clips"]] == [a, b] and cmp_["clips"][0]["measures"]
    # ui-tidy-1228 (contract 0.9.0, additive; D-098): each clip also says which basis its headline numbers use
    assert set(cmp_["clips"][0]) == {"id", "label", "outcome", "measures", "basis", "corrected_by_you", "window", "note",
                                     "unavailable_reason"} and cmp_["clips"][0]["outcome"] == "topped"
    assert cmp_["clips"][0]["basis"] == "whole_clip" and cmp_["clips"][0]["corrected_by_you"] is False
    assert set(cmp_["clips"][0]["measures"][0]) == {"id", "label", "value", "unit", "status", "basis"}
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
    with TestClient(app, base_url=LOCAL) as c:
        set_sex(c)
        ids = [upload(c, video_file).json()["id"] for _ in range(3)]
        states = {c.get(f"/api/clips/{i}").json()["clip"]["state"] for i in ids}
        assert "queued" in states or "running" in states
        for i in ids:
            assert wait_state(c, i, timeout=120)["state"] == "done"
    assert seen["max"] == 1


def test_job_survives_restart_as_failed(data_dir, video_file, fake_stages):
    """A job left running when the server stops becomes failed with the interrupted message at the next start; a queued one is queued again."""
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
    with TestClient(app1, base_url=LOCAL) as c1:
        set_sex(c1)
        first = upload(c1, video_file).json()["id"]
        assert started.wait(10)
        second = upload(c1, video_file).json()["id"]
        assert c1.get(f"/api/clips/{first}").json()["clip"]["state"] == "running"
        assert c1.get(f"/api/clips/{second}").json()["clip"]["state"] == "queued"
        # a second service on the same folder starts while the first is "killed" (its worker is blocked)
        app2 = server.create_app(data_dir=data_dir, source_label="synthetic", start_worker=False)
        with TestClient(app2, base_url=LOCAL) as c2:
            a = c2.get(f"/api/clips/{first}").json()["clip"]
            assert a["state"] == "failed" and a["failure"] == {"stage": "pose", "message": jobs_mod.INTERRUPTED}
            assert [s["status"] for s in a["stages"]] == ["done", "wait", "failed", "wait", "skipped"]
            assert c2.get(f"/api/clips/{second}").json()["clip"]["state"] == "queued"
            assert list(app2.state.jobs.queue) == [second]
        gate.set()
    # and a retry of the interrupted clip works with the real chain
    with TestClient(server.create_app(data_dir=data_dir, source_label="synthetic"), base_url=LOCAL) as c3:
        assert c3.post(f"/api/clips/{first}/retry").status_code == 202
        assert wait_state(c3, first, timeout=120)["state"] == "done"
        assert wait_state(c3, second, timeout=120)["state"] == "done"      # the clip that was only queued runs too


def test_delete_refused_while_running(data_dir, video_file, fake_stages):
    from fastapi.testclient import TestClient
    gate, started = threading.Event(), threading.Event()

    def blocking(video, out_dir, sex, **kw):
        started.set()
        gate.wait(30)

    with TestClient(server.create_app(data_dir=data_dir, run_fn=blocking, source_label="synthetic"), base_url=LOCAL) as c:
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
        assert set(m) - {"shown_with"} == {"id", "label", "unit", "status", "what_it_is", "why_you_might_care", "cannot_say", "decision_refs",
                          "sentence_refs", "technical"}          # status: 0.1.2; plain fields: 0.1.4; shown_with: 0.3.0
        assert m["status"] in ("available", "exploratory", "reference", "not_available")
        for k in ("what_it_is", "why_you_might_care", "cannot_say"):
            assert m[k].strip() and m["sentence_refs"][k], (m["id"], k)        # every sentence rests on a decision entry
        assert m["decision_refs"] == sorted({r for v in m["sentence_refs"].values() for r in v})
        assert m["technical"]["label"] == labels[m["id"]]["label"] and m["unit"].strip()   # 0.3.0: the plain unit may differ
    # 0.3.0: every measure sits in exactly one group, each sentence of a group's explanation has refs; glossary attached
    grouped = [i for g in c["groups"] for i in g["measures"]]
    assert sorted(grouped) == sorted(m["id"] for m in c["measures"])
    assert all(e["text"].strip() and e["refs"] for g in c["groups"] for e in g["explanation"])
    assert c["glossary"]["states"] and c["glossary"]["draft"] is True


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


# ---------------------------------------------------------------- cancel and upload limits (contract 0.1.3, overnight phase 3)

def test_cancel_running_clip_stops_its_process_and_deletes_every_file(client, video_file, monkeypatch):
    """The real process_clip and job queue; the pose stage is a real subprocess (sleep) started through cancel.popen."""
    import subprocess
    from app.backend import cancel
    started, procs = threading.Event(), []

    def slow_pose(video, work, n_frames, progress=None):
        p = cancel.popen(["sleep", "60"], stdout=subprocess.DEVNULL)
        procs.append(p)
        started.set()
        p.wait()
        cancel.forget(p)
        cancel.check()
        raise run_clip.StageError("pose", "Pose estimation failed. See work/pose.log.")

    fake_pose = run_clip.run_pose
    monkeypatch.setattr(run_clip, "run_pose", slow_pose)
    set_sex(client)
    cid = upload(client, video_file).json()["id"]
    assert started.wait(30)
    r = client.post(f"/api/clips/{cid}/cancel")
    assert r.status_code == 200 and r.json() == {"id": cid, "cancelled": True, "deleted": True}
    assert procs[0].poll() is not None, "the pose subprocess was stopped"
    assert not (client.data_dir / "clips" / cid).exists()
    assert client.get(f"/api/clips/{cid}").status_code == 404
    # a finished clip cannot be cancelled; it is deleted instead
    monkeypatch.setattr(run_clip, "run_pose", fake_pose)
    cid2 = upload(client, video_file).json()["id"]
    wait_state(client, cid2)
    assert client.post(f"/api/clips/{cid2}/cancel").json()["error"]["code"] == "not_running"


def test_cancel_queued_clip(data_dir, video_file, fake_stages):
    from fastapi.testclient import TestClient
    gate, started = threading.Event(), threading.Event()

    def blocking(video, out_dir, sex, **kw):
        started.set()
        gate.wait(30)

    with TestClient(server.create_app(data_dir=data_dir, run_fn=blocking, source_label="synthetic"), base_url=LOCAL) as c:
        set_sex(c)
        first = upload(c, video_file).json()["id"]
        assert started.wait(10)
        second = upload(c, video_file).json()["id"]
        assert c.post(f"/api/clips/{second}/cancel").json()["deleted"] is True
        assert not (data_dir / "clips" / second).exists()
        gate.set()
        assert c.get(f"/api/clips/{first}").status_code == 200


def _limits_config(monkeypatch, tmp_path, **over):
    import shutil as sh
    cfg = tmp_path / "config"
    sh.copytree(paths.APP / "config", cfg)          # always from the real config, not an earlier patched copy
    lim = json.loads((cfg / "limits.json").read_text())
    lim.update(over)
    (cfg / "limits.json").write_text(json.dumps(lim))
    monkeypatch.setattr(paths, "CONFIG_DIR", cfg)


def test_upload_over_the_limits_is_refused_with_the_limit_named(client, video_file, monkeypatch, tmp_path):
    set_sex(client)
    lim = client.get("/api/limits").json()
    assert lim["provisional"] is True and lim["max_file_bytes"] > 0 and lim["max_duration_s"] > 0
    _limits_config(monkeypatch, tmp_path, max_file_mb=0.01)            # 10 kB, smaller than the test video
    r = upload(client, video_file)
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"
    assert "10 kB" in r.json()["error"]["message"] and "The largest file the app takes is" in r.json()["error"]["message"]
    _limits_config(monkeypatch, tmp_path / "b", max_duration_s=2)       # the test video is 6 s
    r = upload(client, video_file)
    assert r.status_code == 413 and r.json()["error"]["code"] == "clip_too_long"
    assert "The longest clip the app takes is 2 s" in r.json()["error"]["message"]
    assert client.get("/api/clips").json() == [] and list((client.data_dir / "clips").iterdir()) == []
    # the probe reports the same problem without keeping anything
    pr = client.post("/api/clips/probe", files={"file": ("x.mp4", video_file.read_bytes(), "video/mp4")}).json()
    assert [p["code"] for p in pr["problems"]] == ["clip_too_long"] and pr["video"]["n_frames"] == 60
    assert not list((client.data_dir / "tmp").iterdir())
    nv = client.post("/api/clips/probe", files={"file": ("notes.txt", b"not a video", "text/plain")}).json()
    assert [p["code"] for p in nv["problems"]] == ["unreadable"]


# ---------------------------------------------------------------- PDF export (contract 0.1.5, overnight phase 5)

def _pdf_text_and_images(data: bytes):
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(data))
    text = "\n".join(pg.extract_text() for pg in r.pages)
    images = sum(len(pg.images) for pg in r.pages)
    return " ".join(text.split()), images, r.metadata


def test_pdf_export_contents_and_no_frames(client, video_file, fake_stages):
    set_sex(client)
    fake_stages["empty_wall"] = {"first_free_frame": None, "frames_scanned": 60, "max_scan": 300}   # one warning
    cid = done_clip(client, video_file)
    r = client.get(f"/api/clips/{cid}/export/pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-"
    text, images, meta = _pdf_text_and_images(r.content)
    assert images == 0, "no video frame (or any image) in the PDF"
    cat = json.loads((paths.CONFIG_DIR / "measure_catalogue.json").read_text())
    measures = client.get(f"/api/clips/{cid}").json()["measures"]
    n_warn = sum(c["result"] == "warn" for c in client.get(f"/api/clips/{cid}").json()["checks"])
    assert n_warn == 3          # empty wall, plus the synthetic clip's frame rate and picture size (input warnings, 0.3.0)
    assert video_file.name in text and "Input checks" in text and f"{n_warn} warnings" in text and "Warning" in text
    assert "All measures" in text and "What each measure means" in text and "Method and limits" in text and "Exploratory" in text
    # 0.3.0 (phase 2): front page, two vector charts with captions that point at the appendix page, appendix in 5 s bins
    assert "Clip report" in text and f"Warnings: {n_warn}" in text and "Headline numbers" in text
    import re
    pts = re.findall(r"Figure (\d)\..*?Data table: page (\d+)\.", text)
    assert [p_[0] for p_ in pts] == ["1", "2"], pts
    assert "Chart data" in text and "Table A1" in text and "Table A2" in text and "0 to 5.0 s" in text
    hidden = {i for g in cat["groups"] if g.get("hidden") for i in g["measures"]}      # tips follow-up (OD-41): the pause group
    for m in cat["measures"]:          # a measure shown with another appears in that row ("Same number as ...")
        if m["id"] in hidden:
            assert " ".join(m["label"].split()).lower() not in text.lower(), m["id"]
            continue
        assert " ".join(m["label"].split()).lower() in text.lower(), m["id"]
    for g in cat["groups"]:            # 0.3.0: one shared explanation per group, not one per measure
        if g.get("hidden"):
            continue
        assert g["title"] in text and all(" ".join(e["text"].split())[:40] in text for e in g["explanation"]), g["id"]
    for m in measures:
        if m["value"] is not None:
            assert next(c for c in cat["measures"] if c["id"] == m["id"])["unit"].split()[0] in text
    # the written-evaluation slot is left out until its content exists
    assert "Written evaluation" not in text
    assert "ClimbAnalytics report" in (meta.title or "")


def test_pdf_slots_appear_only_with_content(client, video_file, tmp_path):
    from reportlab.platypus import Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    from app.backend import pdf_report
    set_sex(client)
    cid = done_clip(client, video_file)
    st = getSampleStyleSheet()["BodyText"]
    out = pdf_report.build_for_clip(client.data_dir / "clips" / cid,
                                    slots={"evaluation": [Paragraph("Stand-in evaluation (test only).", st)]})
    text, _, _ = _pdf_text_and_images(out.read_bytes())
    assert "Written evaluation Stand-in evaluation (test only)." in text     # the charts are always drawn (0.3.0)


# ---------------------------------------------------------------- hold layer plumbing (contract 0.2.0, overnight phase 6)
# Hand-written stand-in data only ("source": "synthetic"). No hold or route accuracy is tested or claimed.

FIVE = ["contact_margin_sqrt_area", "min_contact_duration_s", "second_start_window_s", "colour_cutoff_delta_e", "cluster_radius_k"]


def _square(cx, cy, r):
    return [[cx - r, cy - r], [cx + r, cy - r], [cx + r, cy + r], [cx - r, cy + r]]


STAND_IN_LAYOUT = {   # around the synthetic figure's wrists (conftest.write_fake_pose); hand-written, not a detection
    "layout_source": "merge", "frame_index": 0, "n_detections_dropped_by_climber_filter": 0,
    "holds": [dict(id=0, cls="hold", conf=0.9, source_frame=0, centroid=[56.0, 108.0], area=900.0, lab=[50.0, 60.0, 40.0], polygon=_square(56, 108, 15)),
              dict(id=1, cls="hold", conf=0.9, source_frame=0, centroid=[104.0, 108.0], area=900.0, lab=[51.0, 60.0, 40.0], polygon=_square(104, 108, 15)),
              dict(id=2, cls="volume", conf=0.8, source_frame=0, centroid=[20.0, 20.0], area=400.0, lab=None, polygon=_square(20, 20, 10))]}


def test_hold_layer_is_off_and_its_five_settings_are_unset(client, video_file):
    set_sex(client)
    hl = client.get("/api/hold-layer").json()
    assert hl["enabled"] is False and hl["unset_params"] == FIVE and all(v is None for v in hl["params"].values())
    cid = done_clip(client, video_file)
    clip = client.get(f"/api/clips/{cid}").json()["clip"]
    assert next(s for s in clip["stages"] if s["id"] == "holds_route")["status"] == "skipped"
    for ep in ("holds", "route", "contacts", "reference-frame"):
        r = client.get(f"/api/clips/{cid}/{ep}")
        assert r.status_code == 409 and r.json()["error"]["code"] == "not_available", ep
    assert not any((client.data_dir / "clips" / cid / f).exists() for f in ("holds.json", "route.json", "contacts.csv"))


def test_hold_layer_endpoints_and_route_correction_on_stand_in_files(client, video_file):
    from app.backend import holds_route
    set_sex(client)
    cid = done_clip(client, video_file)
    d = client.data_dir / "clips" / cid
    route = {"status": "ok", "start_holds": [0], "route_hold_ids": [0, 1], "finish_hold": 1, "progress_holds": [1, 0], "furthest_hold": 1}
    holds_route.write_outputs(d, STAND_IN_LAYOUT, [], route, {"unknown_share": {}, "short_dropped": 0}, {k: None for k in FIVE})
    (d / "reference.jpg").write_bytes((d / "thumb.jpg").read_bytes())
    h = client.get(f"/api/clips/{cid}/holds").json()
    assert h["exploratory"] is True and [x["id"] for x in h["holds"]] == [0, 1, 2] and h["holds"][2]["class"] == "volume"
    assert client.get(f"/api/clips/{cid}/reference-frame").headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/clips/{cid}/contacts").json() == {"exploratory": True, "contacts": []}
    r = client.get(f"/api/clips/{cid}/route").json()
    assert r["route_hold_ids"] == [0, 1] and r["corrected"] is False and r["exploratory"] is True
    # tap-to-correct: remove 1, add 2; the found route is kept beside the corrected one
    r = client.put(f"/api/clips/{cid}/route/correction", json={"add": [2], "remove": [1]}).json()
    assert r["route_hold_ids"] == [0, 2] and r["found_route_hold_ids"] == [0, 1] and r["corrected"] is True
    assert client.put(f"/api/clips/{cid}/route/correction", json={"add": [99]}).status_code == 400
    assert client.put(f"/api/clips/{cid}/route/correction", json={"add": [1], "remove": [1]}).status_code == 400
    assert client.delete(f"/api/clips/{cid}/route/correction").json()["route_hold_ids"] == [0, 1]
    # measures do not change with a correction (it is a label only)
    before = client.get(f"/api/clips/{cid}").json()["measures"]
    client.put(f"/api/clips/{cid}/route/correction", json={"remove": [0, 1]})
    assert client.get(f"/api/clips/{cid}").json()["measures"] == before
    assert client.delete(f"/api/clips/{cid}").status_code == 204 and not d.exists()


def test_hold_stage_runs_through_hold_contact_when_all_five_are_set(client, video_file, monkeypatch, tmp_path):
    """Wiring only. The five values below are TEST-ONLY numbers to make the code path run; they are not settings and
    say nothing about what the values should be. The layout is the hand-written stand-in (the detector is not run)."""
    import shutil as sh
    from app.backend import holds_route
    cfg = tmp_path / "config"
    sh.copytree(paths.CONFIG_DIR, cfg)
    hl = json.loads((cfg / "hold_layer.json").read_text())
    hl["params"] = dict(zip(FIVE, [0.5, 0.2, 1.0, 10.0, 5.0]))    # test-only
    (cfg / "hold_layer.json").write_text(json.dumps(hl))
    monkeypatch.setattr(paths, "CONFIG_DIR", cfg)
    monkeypatch.setattr(holds_route, "layout", lambda video, boxes, first_free, work: json.loads(json.dumps(STAND_IN_LAYOUT)))
    set_sex(client)
    cid = done_clip(client, video_file)
    clip = client.get(f"/api/clips/{cid}").json()["clip"]
    assert next(s for s in clip["stages"] if s["id"] == "holds_route")["status"] == "done", clip.get("holds_route")
    r = client.get(f"/api/clips/{cid}/route").json()
    assert r["params"] == hl["params"] and r["status"] in ("ok", "no_hand_contact_on_a_hold", "unknown_before_start", "start_hold_has_no_colour")
    contacts = client.get(f"/api/clips/{cid}/contacts").json()["contacts"]
    assert all(c["hold_id"] in (0, 1, 2) and c["limb"] in ("left_wrist", "right_wrist", "left_ankle", "right_ankle") for c in contacts)
    assert len(contacts) > 0, "the synthetic wrists start inside the stand-in squares"


def test_low_disk_refuses_upload_and_probe_with_a_plain_message(client, video_file, monkeypatch):
    """Overnight phase 9: pins the low-disk refusal (507 low_disk) added after the robustness run."""
    import collections
    import shutil as sh
    set_sex(client)
    du = collections.namedtuple("du", "total used free")
    monkeypatch.setattr(sh, "disk_usage", lambda _p: du(10**12, 10**12 - 500 * 10**6, 500 * 10**6))   # 500 MB free
    with open(video_file, "rb") as f:
        pr = client.post("/api/clips/probe", files={"file": ("clip.mp4", f, "video/mp4")}).json()
    assert [p["code"] for p in pr["problems"]] == ["low_disk"] and "2.0 GB" in pr["problems"][0]["message"]
    r = upload(client, video_file)
    assert r.status_code == 507 and r.json()["error"]["code"] == "low_disk"
    assert client.get("/api/clips").json() == [] or all(c["state"] != "queued" for c in client.get("/api/clips").json())


def test_partly_read_file_gets_a_warning_check_only_when_frames_are_missing():
    """Overnight phase 9: pins the fix for a damaged clip that decoded 135 of 362 frames and finished with no warning."""
    assert run_clip.frames_read_check(362, 362, 30.0) is None
    assert run_clip.frames_read_check(362, 360, 30.0) is None           # within the 2% margin
    assert run_clip.frames_read_check(None, 100, 30.0) is None
    w = run_clip.frames_read_check(362, 135, 30.0)
    assert w["id"] == "frames_read" and w["result"] == "warn" and "135 of 362" in w["detail"] and "4.5 s" in w["detail"]


def test_damaged_results_file_gives_a_plain_json_error(client, video_file, fake_stages):
    """Phase 6 error audit: a damaged measures.json used to give a bare 500 ("Request failed (500)" on screen)."""
    set_sex(client)
    cid = done_clip(client, video_file)
    (client.data_dir / "clips" / cid / "measures.json").write_text('{"measures": [')
    r = client.get(f"/api/clips/{cid}")
    assert r.status_code == 500 and r.json()["error"]["code"] == "damaged_file"
    assert "delete it and upload the video again" in r.json()["error"]["message"]
    (client.data_dir / "clips" / cid / "play.mp4").unlink()
    (client.data_dir / "clips" / cid / "measures.json").write_text('{"schema_version": "0.1", "measures": []}')
    r = client.get(f"/api/clips/{cid}/export/overlay")
    assert r.status_code == 409 and r.json()["error"]["code"] == "file_missing" and "play.mp4" in r.json()["error"]["message"]
