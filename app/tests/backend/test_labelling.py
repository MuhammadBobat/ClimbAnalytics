"""Labelling job 6 (contract 0.7.0, D-095): the hidden labelling page's back end. Synthetic clips only; the labels file is a
scratch copy (CLIMB_LABELS_FILE) of the fixed fixture fixtures/own_clips_v0.json, never evaluation/labels/own_clips_v0.json."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pytest

from app.backend import labelling, paths
from test_tips import _pelvis_path, write_clip

# ui-tidy-1228-fix: a fixed committed copy (app/tests/backend/fixtures/own_clips_v0.json, from commit 55467e0), never the
# live evaluation/labels/own_clips_v0.json, so these tests pass while the author has uncommitted labels in progress
REAL_LABELS = Path(__file__).resolve().parent / "fixtures" / "own_clips_v0.json"
SQ = lambda x, y, r=20: [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]]  # noqa: E731
HOLDS = [{"id": 0, "class": "hold", "polygon": SQ(500, 800), "centroid": [500, 800], "conf": 0.9},
         {"id": 1, "class": "hold", "polygon": SQ(600, 700), "centroid": [600, 700], "conf": 0.9},
         {"id": 2, "class": "descent_hold", "polygon": SQ(300, 300), "centroid": [300, 300], "conf": 0.9}]


@pytest.fixture()
def labels_file(data_dir, monkeypatch) -> Path:
    p = data_dir / "labels.json"
    shutil.copy(REAL_LABELS, p)
    monkeypatch.setenv("CLIMB_LABELS_FILE", str(p))
    return p


@pytest.fixture()
def lclient(client, labels_file, monkeypatch):
    def fake_layout(video, boxes, first_free, work):
        (work.parent / "reference.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        return {"layout_source": "merge", "frame_index": 0,
                "holds": [{"id": h["id"], "cls": h["class"], "polygon": h["polygon"], "centroid": h["centroid"], "conf": h["conf"]} for h in HOLDS]}
    monkeypatch.setattr(labelling, "run_layout", fake_layout)
    (client.data_dir / "clips").mkdir(exist_ok=True)
    d = write_clip(client.data_dir, "c_0000bb01", _pelvis_path(), name="IMG_2416.MOV")
    (d / "original.mp4").write_bytes(b"x")
    client.clip_dir = d
    return client


def _start(c):
    r = c.post("/api/labelling/clips/c_0000bb01/labellings")
    assert r.status_code == 201
    return r.json()["id"]


def test_guess_hidden_until_reveal_then_every_change_needs_a_reason(lclient, labels_file):
    c = lclient
    lid = _start(c)
    assert c.get(f"/api/labelling/clips/c_0000bb01/labellings/{lid}/guess").status_code == 409
    r = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{lid}", json={"start_s": 1.0, "end_s": 8.0, "pauses": [{"start_s": 2, "end_s": 5.5}]})
    assert r.status_code == 200 and r.json()["revisions"] == [], "first pass: no record of changes"
    g = c.post(f"/api/labelling/clips/c_0000bb01/labellings/{lid}/reveal")
    assert g.status_code == 200
    body = g.json()
    assert body["labelling"]["guess_seen_at"] and body["guess"]["schema"] == "climbanalytics.system_output.v1"
    assert body["guess"]["contacts"]["status"] == "not_available", "hold layer off: no contacts"
    assert next(x for x in json.loads(labels_file.read_text())["clips"] if x["clip"] == "IMG_2416.MOV")["labellings"][0]["guess_seen_at"], "recorded in the file before it is shown"
    bad = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{lid}", json={"start_s": 1.5, "end_s": 8.0, "pauses": [{"start_s": 2, "end_s": 5.5}]})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "reason_required"
    ok = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{lid}", json={"start_s": 1.5, "end_s": 8.0, "pauses": [{"start_s": 2, "end_s": 5.5}],
                                                                           "reason": "Feet left the floor later."})
    rev = ok.json()["revisions"]
    assert len(rev) == 1 and rev[0]["post_hoc"] is True and rev[0]["field"] == "start_s"
    assert (rev[0]["before"], rev[0]["after"], rev[0]["reason"]) == (1.0, 1.5, "Feet left the floor later.") and rev[0]["date"]
    same = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{lid}", json={"start_s": 1.5, "end_s": 8.0, "pauses": [{"start_s": 2, "end_s": 5.5}]})
    assert same.status_code == 200 and len(same.json()["revisions"]) == 1, "no change, no reason needed, no revision"
    assert c.get(f"/api/labelling/clips/c_0000bb01/labellings/{lid}/guess").status_code == 200


def test_v0_fields_are_kept_and_a_relabel_keeps_both_versions(lclient, labels_file):
    c = lclient
    before = {k: v for k, v in next(x for x in json.loads(labels_file.read_text())["clips"] if x["clip"] == "IMG_2416.MOV").items()}
    l1 = _start(c)
    c.put(f"/api/labelling/clips/c_0000bb01/labellings/{l1}", json={"start_s": 1.0, "end_s": 8.0})
    c.post(f"/api/labelling/clips/c_0000bb01/labellings/{l1}/reveal")
    l2 = _start(c)
    assert l2 == "L2"
    doc = json.loads(labels_file.read_text())
    e = next(x for x in doc["clips"] if x["clip"] == "IMG_2416.MOV")
    assert {k: e[k] for k in before} == before, "the v0 fields are unchanged"
    assert doc["revisions"] == json.loads(REAL_LABELS.read_text())["revisions"], "the top-level revisions are unchanged"
    assert [l["id"] for l in e["labellings"]] == ["L1", "L2"] and e["labellings"][0]["start_s"] == 1.0
    assert e["labellings"][1]["prior_guess_seen"] is True and e["labellings"][1]["start_s"] is None
    r = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{l1}", json={"start_s": 2.0})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_latest"
    v = c.get("/api/labelling/clips/c_0000bb01").json()
    assert v["current"]["id"] == "L2" and "start_s" not in v["labellings"][0], "earlier labellings only as summaries"


def test_contacts_need_the_layout_and_keep_its_fingerprint(lclient):
    c = lclient
    lid = _start(c)
    url = f"/api/labelling/clips/c_0000bb01/labellings/{lid}"
    contact = {"limb": "left_hand", "hold_id": 1, "start_s": 1.0, "end_s": 2.5}
    assert c.put(url, json={"contacts": [contact]}).json()["error"]["code"] == "no_layout"
    assert c.get("/api/labelling/clips/c_0000bb01/reference-frame").status_code == 409
    r = c.post("/api/labelling/clips/c_0000bb01/layout")
    assert r.status_code == 201 and r.json()["source"] == "labelling" and r.json()["has_reference"]
    assert c.post("/api/labelling/clips/c_0000bb01/layout").status_code == 409, "never overwritten"
    assert c.get("/api/labelling/clips/c_0000bb01/reference-frame").status_code == 200
    saved = c.put(url, json={"contacts": [contact]}).json()
    assert saved["contacts"][0]["hold_centroid"] == [600.0, 700.0] and saved["contacts"][0]["hold_class"] == "hold"
    assert saved["layout"]["source"] == "labelling" and saved["layout"]["fingerprint"] == labelling.fingerprint(HOLDS)
    for bad in ({**contact, "hold_id": 9}, {**contact, "hold_id": 2}, {**contact, "limb": "nose"}, {**contact, "end_s": 0.5}):
        assert c.put(url, json={"contacts": [bad]}).status_code == 400, bad
    assert c.put(url, json={"start_s": 5.0, "end_s": 4.0}).status_code == 400


def test_guess_from_the_hold_layer_gives_contacts_moves_start_and_tags(lclient):
    c = lclient
    d = c.clip_dir
    paths.write_json_atomic(d / "holds.json", {"schema_version": "0.2", "holds": HOLDS})
    paths.write_json_atomic(d / "route.json", {"status": "ok", "start_holds": [0], "route_hold_ids": [0, 1], "finish_hold": 1})
    # app contacts at 10 fps: both feet on hold 0 throughout; left hand 0 -> 1; right hand on 0 then 1
    rows = [(0, "left_ankle", 0, 99), (0, "right_ankle", 0, 99), (0, "left_wrist", 0, 29), (1, "left_wrist", 40, 99),
            (0, "right_wrist", 0, 49), (1, "right_wrist", 60, 99)]
    with open(d / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hold_id", "limb", "class", "start_frame", "end_frame", "start_s", "duration_s", "provenance"])
        for h, limb, a, b in rows:
            w.writerow([h, limb, "hold", a, b, a / 10, (b + 1 - a) / 10, "observed"])
    lid = _start(c)
    lab = [{"limb": "left_hand", "hold_id": 0, "start_s": 0.0, "end_s": 3.0}, {"limb": "left_hand", "hold_id": 1, "start_s": 4.0, "end_s": 10.0},
           {"limb": "right_hand", "hold_id": 1, "start_s": 0.5, "end_s": 1.0}]
    r = c.put(f"/api/labelling/clips/c_0000bb01/labellings/{lid}", json={"contacts": lab})
    assert r.status_code == 200 and r.json()["layout"]["source"] == "hold_layer"
    g = c.post(f"/api/labelling/clips/c_0000bb01/labellings/{lid}/reveal").json()
    assert g["guess"]["contacts"]["status"] == "ok" and len(g["guess"]["contacts"]["events"]) == 6
    assert g["guess"]["moves"] == {**g["guess"]["moves"], "status": "ok", "hand_moves": 2}
    assert g["guess"]["start"]["hold_based"] == {"status": "ok", "t_s": 0.0}
    assert g["guess"]["end"]["hold_based"]["status"] == "ok", "both hands on the top route hold (hold 1) from 6.0 s"
    assert g["guess"]["end"]["hold_based"]["t_s"] == 6.0
    cmp = g["compare"]["contacts"]
    assert cmp["label_tags"] == ["hit", "missed", "hit"], "labels sorted by start: left 0, right 1, left 1"
    assert cmp["groups"]["hands"]["counts"]["extra"] == 2, "right hand on 0 and on 1 have no label in time"


def test_page_is_not_in_the_navigation():
    shell = (paths.FRONTEND_DIR / "js/shell.js").read_text()
    assert "labelling" not in shell
    main = (paths.FRONTEND_DIR / "js/main.js").read_text()
    assert "route('/labelling', null," in main and "route('/labelling/:id', null," in main
