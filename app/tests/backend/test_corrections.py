"""Job 7 (contract 0.8.0; DECISIONS.md D-090, D-097) and ui-tidy-1228 (contract 0.9.0; D-098 headline basis, D-099): the Moves tab and the climber's corrections. Synthetic clips and
hand-written contact data only ("source": "synthetic"); no footage, no model. The hold layer has no real settings, so
nothing here says anything about real clips."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from app.backend import corrections, labelling, paths
from test_tips import _pdf_text, _pelvis_path, write_clip

CID = "c_0000cc01"
SQ = lambda x, y, r=20: [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]]  # noqa: E731
HOLDS = [{"id": 0, "class": "hold", "polygon": SQ(500, 800), "centroid": [500, 800], "conf": 0.9},
         {"id": 1, "class": "hold", "polygon": SQ(600, 700), "centroid": [600, 700], "conf": 0.9},
         {"id": 3, "class": "hold", "polygon": SQ(550, 750), "centroid": [550, 750], "conf": 0.9},
         {"id": 4, "class": "volume", "polygon": SQ(700, 600), "centroid": [700, 600], "conf": 0.9}]
# 10 fps, 100 frames: both feet on hold 0 throughout; left hand 0 -> 3 -> 1; right hand 0 -> 1
CONTACTS = [(0, "left_ankle", 0, 99), (0, "right_ankle", 0, 99), (0, "left_wrist", 0, 19), (3, "left_wrist", 25, 39),
            (1, "left_wrist", 45, 99), (0, "right_wrist", 0, 49), (1, "right_wrist", 60, 99)]
L1, L2, R1 = "left_wrist@2.000", "left_wrist@4.000", "right_wrist@5.000"
SYSTEM_FILES = ("frames.csv", "measures.json", "contacts.csv", "route.json", "holds.json", "checks.json")


def _scorer():
    spec = importlib.util.spec_from_file_location("score_own_labels", paths.REPO / "validation" / "score_own_labels.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hold_files(d: Path) -> None:
    paths.write_json_atomic(d / "holds.json", {"schema_version": "0.2", "exploratory": True, "holds": HOLDS})
    paths.write_json_atomic(d / "route.json", {"schema_version": "0.2", "exploratory": True, "status": "ok", "start_holds": [0],
                                               "route_hold_ids": [0, 1, 3], "finish_hold": 1})
    with open(d / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hold_id", "limb", "class", "start_frame", "end_frame", "start_s", "duration_s", "provenance"])
        for h, limb, a, b in CONTACTS:
            w.writerow([h, limb, "hold", a, b, a / 10, (b + 1 - a) / 10, "observed"])
    clip = paths.load_json(d / "clip.json")
    for s in clip["stages"]:
        if s["id"] == "holds_route":
            s["status"] = "done"
    paths.write_json_atomic(d / "clip.json", clip)


@pytest.fixture()
def hc(client):
    """A done synthetic clip with hand-written hold-layer output (the stage's files, as holds_route.write_outputs writes)."""
    (client.data_dir / "clips").mkdir(exist_ok=True)
    d = write_clip(client.data_dir, CID, _pelvis_path(), name="SYNTH_MOVES.MOV")
    _hold_files(d)
    client.clip_dir = d
    return client


def _switch(c, on: bool):
    r = c.put("/api/settings", json={"show_hold_results": on})
    assert r.status_code == 200 and r.json()["show_hold_results"] is on


def _hashes(d: Path) -> dict:
    return {n: hashlib.sha256((d / n).read_bytes()).hexdigest() for n in SYSTEM_FILES if (d / n).exists()}


# ---------------------------------------------------------------- phase 1: the Moves tab

def test_switch_is_off_by_default_and_hides_every_hold_based_answer(hc):
    c = hc
    assert c.get("/api/settings").json().get("show_hold_results", False) is False
    m = c.get(f"/api/clips/{CID}/moves").json()
    assert m["shown"] is False and m["status"] == "hidden" and "system" not in m and "Settings" in m["reason"]
    assert c.put(f"/api/clips/{CID}/corrections/moves", json={"remove": [R1]}).status_code == 409
    assert c.put(f"/api/clips/{CID}/corrections/route", json={"add": [], "remove": [1]}).status_code == 409
    assert c.get(f"/api/clips/{CID}/export/moves-csv").status_code == 409
    v = c.get(f"/api/clips/{CID}/corrections").json()
    assert v["can_correct"] == {"window": True, "route": False, "moves": False}


def test_move_list_in_time_order_hands_numbered_feet_not_and_flagged(hc):
    c = hc
    _switch(c, True)
    m = c.get(f"/api/clips/{CID}/moves").json()
    assert m["status"] == "ok" and m["exploratory"] and m["unvalidated"] and m["display_allowed"] is False
    rows = m["system"]["rows"]
    assert [r["key"] for r in rows] == [L1, L2, R1], "time order (release time)"
    assert [r["number"] for r in rows] == [1, 2, 3]
    assert (rows[0]["from_hold"], rows[0]["to_hold"]) == (0, 3) and rows[0]["limb_name"] == "Left hand"
    assert rows[0]["grasp_time_s"] == 2.5 and rows[0]["reach_time_s"] == 0.5 and rows[0]["time_on_previous_hold_s"] == 2.0
    s = m["system"]["summary"]
    assert s["hand_moves"] == 3 and s["climb_start"]["t_s"] == 0.0 and s["climb_start"]["source"] == "holds"
    assert s["top_hold"] == {"status": "reached_the_top_hold", "hold_id": 1, "time_s": 6.0, "corrected_by_you": False}
    assert m["corrected"] is None


def test_foot_rows_carry_the_lower_reliability_flag_and_no_number(hc):
    c = hc
    # the left foot steps from hold 0 to hold 3 at 7 s
    rows = [r for r in CONTACTS if r[1] != "left_ankle"] + [(0, "left_ankle", 0, 69), (3, "left_ankle", 80, 99)]
    with open(c.clip_dir / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hold_id", "limb", "class", "start_frame", "end_frame", "start_s", "duration_s", "provenance"])
        for h, limb, a, b in rows:
            w.writerow([h, limb, "hold", a, b, a / 10, (b + 1 - a) / 10, "observed"])
    _switch(c, True)
    rows = c.get(f"/api/clips/{CID}/moves").json()["system"]["rows"]
    foot = [r for r in rows if not r["is_hand"]]
    assert len(foot) == 1 and foot[0]["number"] is None and foot[0]["limb_name"] == "Left foot"
    assert any(x["id"] == "lower_reliability_ankle_point" for x in foot[0]["reliability"])
    assert [r["number"] for r in rows if r["is_hand"]] == [1, 2, 3]


def test_same_moves_as_the_labelling_guess_and_the_scorer(hc):
    c = hc
    _switch(c, True)
    m = c.get(f"/api/clips/{CID}/moves").json()
    clip = paths.load_json(c.clip_dir / "clip.json")
    g = labelling.system_guess(clip, c.clip_dir)
    assert g["moves"]["hand_moves"] == m["system"]["summary"]["hand_moves"]
    assert g["start"]["hold_based"]["t_s"] == m["system"]["summary"]["climb_start"]["t_s"]


def test_not_available_without_hold_data(client):
    (client.data_dir / "clips").mkdir(exist_ok=True)
    write_clip(client.data_dir, "c_0000cc02", _pelvis_path())
    _switch(client, True)
    m = client.get("/api/clips/c_0000cc02/moves").json()
    assert m["status"] == "not_available" and "five settings" in m["reason"]
    assert client.put("/api/clips/c_0000cc02/corrections/moves", json={"remove": ["x"]}).status_code == 409


# ---------------------------------------------------------------- phase 2: corrections

def test_window_correction_recalculates_window_measures_and_move_numbers(hc):
    c = hc
    before = _hashes(c.clip_dir)
    v = c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 4.2, "end_s": 9.0}).json()
    assert v["corrected"] and v["parts"] == ["window"]
    w = v["window"]
    assert w["corrected_by_you"] and w["available"] and (w["first"], w["last"]) == (42, 90)
    assert {x["id"] for x in w["measures"]} >= {"pelvis_speed_median", "state_share_unknown"}
    assert all(x["corrected_by_you"] for x in w["measures"])
    _switch(c, True)
    m = c.get(f"/api/clips/{CID}/moves").json()
    cr = m["corrected"]
    assert cr["summary"]["climb_start"] == {**cr["summary"]["climb_start"], "t_s": 4.2, "corrected_by_you": True}
    nums = {r["key"]: r["number"] for r in cr["rows"]}
    assert nums == {L1: None, L2: 1, R1: 2}, "the move that completes before your start is no longer numbered"
    assert cr["summary"]["hand_moves"] == 2 and m["system"]["summary"]["hand_moves"] == 3, "the app's own list is kept"
    assert next(r for r in cr["rows"] if r["key"] == L2)["correction"] == "renumbered"
    assert _hashes(c.clip_dir) == before, "no system file changed"
    # the whole-clip measures do not change
    assert c.get(f"/api/clips/{CID}").json()["measures"] == paths.load_json(c.clip_dir / "measures.json")["measures"]


def test_window_validation(hc):
    c = hc
    assert c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 5, "end_s": 4}).status_code == 400
    assert c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 99}).status_code == 400
    assert c.put(f"/api/clips/{CID}/corrections/window", json={}).status_code == 400
    r = c.put(f"/api/clips/{CID}/corrections/window", json={"end_s": 6.0})
    assert r.status_code == 200 and r.json()["window"]["first"] == 0


def test_merge_remove_add_moves_and_undo(hc):
    c = hc
    _switch(c, True)
    r = c.put(f"/api/clips/{CID}/corrections/moves", json={"merge": [[L1, L2]]})
    assert r.status_code == 200 and r.json()["parts"] == ["moves"]
    cr = c.get(f"/api/clips/{CID}/moves").json()["corrected"]
    merged = cr["rows"][0]
    assert merged["key"] == f"{L1}+{L2}" and merged["correction"] == "merged" and merged["corrected_by_you"]
    assert (merged["from_hold"], merged["to_hold"], merged["grasp_time_s"], merged["reach_time_s"]) == (0, 1, 4.5, 2.5)
    assert [x["number"] for x in cr["rows"]] == [1, 2] and cr["summary"]["hand_moves"] == 2
    # replace with a remove and an add
    c.put(f"/api/clips/{CID}/corrections/moves", json={"remove": [R1], "add": [{"limb": "right_hand", "release_s": 7.0, "grasp_s": 7.6, "to_hold": 3}]})
    cr = c.get(f"/api/clips/{CID}/moves").json()["corrected"]
    keys = [x["key"] for x in cr["rows"]]
    assert R1 not in keys and keys[-1] == "added-1"
    added = cr["rows"][-1]
    assert added["correction"] == "added" and added["from_hold"] == 1 and added["to_hold"] == 3 and added["reach_time_s"] == 0.6
    assert added["time_on_previous_hold_s"] == 1.0, "from the right hand's grasp of hold 1 at 6.0 s"
    assert [x["number"] for x in cr["rows"]] == [1, 2, 3]
    # undo the moves part: back to the app's version
    v = c.delete(f"/api/clips/{CID}/corrections/moves").json()
    assert v["corrected"] is False and c.get(f"/api/clips/{CID}/moves").json()["corrected"] is None
    hist = corrections.load(c.clip_dir)["history"]
    assert [h["part"] for h in hist] == ["moves", "moves", "moves"] and hist[-1]["after"] is None


def test_move_edit_validation(hc):
    c = hc
    _switch(c, True)
    bad = [{"merge": [[L1, R1]]}, {"merge": [[L1]]}, {"remove": ["nope"]}, {"remove": [L1], "merge": [[L1, L2]]},
           {"add": [{"limb": "left_hand", "release_s": 3, "grasp_s": 2}]}, {"add": [{"limb": "tail", "release_s": 1, "grasp_s": 2}]},
           {"add": [{"limb": "left_hand", "release_s": 1, "grasp_s": 2, "to_hold": 99}]}, {}]
    for b in bad:
        assert c.put(f"/api/clips/{CID}/corrections/moves", json=b).status_code == 400, b


def test_route_correction_changes_the_top_hold_and_is_marked(hc):
    c = hc
    _switch(c, True)
    v = c.put(f"/api/clips/{CID}/corrections/route", json={"add": [], "remove": [1]}).json()
    assert v["route"]["route_hold_ids"] == [0, 3] and v["route"]["corrected_by_you"]
    cr = c.get(f"/api/clips/{CID}/moves").json()["corrected"]
    assert cr["summary"]["top_hold"] == {"status": "not_reached", "hold_id": 3, "time_s": None, "corrected_by_you": True}
    assert [x["number"] for x in cr["rows"]] == [1, 2, 3] and not any(x["corrected_by_you"] for x in cr["rows"])
    r = c.get(f"/api/clips/{CID}/route").json()
    assert r["corrected"] and r["corrected_by_you"] and r["found_route_hold_ids"] == [0, 1, 3]
    # the 0.2.0 endpoint writes the same part
    c.put(f"/api/clips/{CID}/route/correction", json={"add": [], "remove": [3]})
    assert corrections.load(c.clip_dir)["route"]["remove"] == [3]
    c.delete(f"/api/clips/{CID}/route/correction")
    assert corrections.load(c.clip_dir)["route"] is None


def test_legacy_route_correction_file_is_still_read(hc):
    d = hc.clip_dir
    paths.write_json_atomic(d / "route_correction.json", {"add": [], "remove": [1], "start_holds": None, "updated_at": "x"})
    assert hc.get(f"/api/clips/{CID}/route").json()["route_hold_ids"] == [0, 3]
    assert corrections.load(d)["route"]["remove"] == [1]


def test_undo_all(hc):
    c = hc
    _switch(c, True)
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0})
    c.put(f"/api/clips/{CID}/corrections/moves", json={"remove": [R1]})
    assert set(c.get(f"/api/clips/{CID}/corrections").json()["parts"]) == {"window", "moves"}
    v = c.delete(f"/api/clips/{CID}/corrections").json()
    assert v["corrected"] is False and v["window"] is None
    assert c.get(f"/api/clips/{CID}/moves").json()["corrected"] is None


# ---------------------------------------------------------------- corrections are never labels

def test_corrections_file_is_marked_and_kept_apart(hc):
    c = hc
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0})
    doc = json.loads((c.clip_dir / "corrections.json").read_text())
    assert doc["kind"] == "climber_correction" and doc["not_a_label"] is True and doc["schema"].startswith("climbanalytics.climber_corrections")
    assert not (c.clip_dir / "labelling").exists()


def test_guess_is_the_same_with_and_without_corrections(hc):
    c = hc
    clip = paths.load_json(c.clip_dir / "clip.json")
    strip = lambda g: {k: v for k, v in g.items() if k not in ("made_at", "git_commit")}  # noqa: E731
    before = strip(labelling.system_guess(clip, c.clip_dir))
    _switch(c, True)
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 4.2, "end_s": 9.0})
    c.put(f"/api/clips/{CID}/corrections/route", json={"add": [], "remove": [1]})
    c.put(f"/api/clips/{CID}/corrections/moves", json={"merge": [[L1, L2]], "remove": [R1]})
    assert strip(labelling.system_guess(clip, c.clip_dir)) == before


def test_scorer_and_labelling_tool_refuse_corrections(hc, tmp_path, monkeypatch):
    c = hc
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0})
    doc = json.loads((c.clip_dir / "corrections.json").read_text())
    exp = c.get(f"/api/clips/{CID}/export/corrections")
    assert exp.status_code == 200 and exp.json()["kind"] == "climber_correction" and exp.json()["not_a_label"] is True
    sc = _scorer()
    for obj in (doc, exp.json()):
        assert sc.is_climber_correction(obj)
        with pytest.raises(ValueError):
            sc.score_clip(obj, {"schema": sc.SCHEMA})
        with pytest.raises(ValueError):
            sc.score_all({"clips": [obj]}, {})
    folder = tmp_path / "guesses"
    folder.mkdir()
    (folder / "x.json").write_text(json.dumps({**doc, "schema": sc.SCHEMA, "clip": "SYNTH_MOVES.MOV"}))
    assert sc.load_guesses(folder) == {}, "a corrections file is never read as a system output"
    lf = tmp_path / "labels.json"
    lf.write_text(json.dumps(doc))
    monkeypatch.setenv("CLIMB_LABELS_FILE", str(lf))
    with pytest.raises(labelling.LabelError):
        labelling.load_doc()


# ---------------------------------------------------------------- exports and the PDF

def test_moves_csv_marks_corrected_rows(hc):
    c = hc
    _switch(c, True)
    c.put(f"/api/clips/{CID}/corrections/moves", json={"merge": [[L1, L2]]})
    rows = list(csv.DictReader(c.get(f"/api/clips/{CID}/export/moves-csv").text.splitlines()))
    assert list(rows[0].keys()) == corrections.MOVES_CSV_COLUMNS
    assert [r["source"] for r in rows] == ["corrected by you", "corrected by you"], "merged; and renumbered 3 -> 2"
    c.put(f"/api/clips/{CID}/corrections/moves", json={"remove": [R1]})
    rows = list(csv.DictReader(c.get(f"/api/clips/{CID}/export/moves-csv").text.splitlines()))
    assert [r["source"] for r in rows] == ["app", "app"], "removing the last move changes no other row"


def test_export_corrections_needs_a_correction(hc):
    assert hc.get(f"/api/clips/{CID}/export/corrections").status_code == 409


def test_frames_csv_export_is_unchanged_by_a_correction(hc):
    c = hc
    a = c.get(f"/api/clips/{CID}/export/csv").text
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0, "end_s": 8.0})
    assert c.get(f"/api/clips/{CID}/export/csv").text == a


def test_pdf_marks_the_corrected_window_and_has_nothing_hold_based(hc):
    c = hc
    _switch(c, True)
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0, "end_s": 8.0})
    c.put(f"/api/clips/{CID}/corrections/moves", json={"remove": [R1]})
    text = _pdf_text(c.clip_dir)
    # ui-tidy-1228 (D-098, D-099): one headline set on the corrected basis, marked once with an asterisk line and one
    # "Corrected by you" label; no separate window section and no per-row "Marked" column
    assert text.count("Corrected by you") == 1 and "* Based on your corrected start and end (1 s to 8 s)" in text
    assert "Headline numbers *" in text and "All measures *" in text
    assert "Measures inside your climb window" not in text and "Marked" not in text
    assert "The shaded part is your corrected start and end" in text
    for word in ("Moves", "move list", "hand moves", "top hold", "Hold 1"):
        assert word not in text, word


def test_pdf_without_corrections_has_no_corrected_section(hc):
    assert "Corrected by you" not in _pdf_text(hc.clip_dir)


# ---------------------------------------------------------------- ui-tidy-1228: one set of headline numbers (D-098)

def _hl(c):
    return c.get(f"/api/clips/{CID}").json()["headline"]


def test_headline_is_the_whole_clip_without_a_correction(hc):
    c = hc
    d = c.get(f"/api/clips/{CID}").json()
    h = d["headline"]
    assert h["basis"] == "whole_clip" and h["corrected_by_you"] is False and h["note"] is None
    assert [{k: v for k, v in m.items() if k != "basis"} for m in h["measures"]] == d["measures"]


def test_headline_is_the_window_after_a_correction_and_undo_restores_it(hc):
    c = hc
    whole = c.get(f"/api/clips/{CID}").json()["measures"]
    w = c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.2, "end_s": 8.55}).json()["window"]
    h = _hl(c)
    assert h["basis"] == "corrected_window" and h["corrected_by_you"] and h["label"] == "Corrected by you"
    assert h["note"] == "* Based on your corrected start and end (1.2 s to 8.55 s)"
    win = {m["id"]: m["value"] for m in w["measures"]}
    by = {m["id"]: m for m in h["measures"]}
    for mid in ("pelvis_speed_median", "state_share_unknown", "state_share_traction"):
        assert by[mid]["value"] == win[mid] and by[mid]["basis"] == "corrected_window", mid
    # D-098 item 9: the pause measures are not recalculated; they keep the whole-clip value and say so
    for mid in ("plateau_count", "plateau_total_s", "plateau_share_of_clip"):
        if mid in by:
            assert by[mid]["basis"] == "whole_clip" and by[mid]["value"] == next(m["value"] for m in whole if m["id"] == mid)
    # the whole-clip measures in `measures` and on disk are unchanged
    assert c.get(f"/api/clips/{CID}").json()["measures"] == whole
    c.delete(f"/api/clips/{CID}/corrections/window")
    assert _hl(c)["basis"] == "whole_clip"


def test_export_corrections_states_the_headline_basis(hc):
    c = hc
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0})
    e = c.get(f"/api/clips/{CID}/export/corrections").json()
    assert e["headline_basis"]["basis"] == "corrected_window"
    assert e["headline_basis"]["note"] == "* Based on your corrected start and end (1 s to the end of the clip)"


def test_compare_uses_each_headline_and_warns_on_different_bases(hc):
    c = hc
    from test_tips import write_clip as wc
    d2 = wc(c.data_dir, "c_0000cc02", _pelvis_path(), name="SYNTH_B.MOV")
    rid = c.post("/api/routes", json={"name": "R"}).json()["id"]
    for cid in (CID, "c_0000cc02"):
        assert c.patch(f"/api/clips/{cid}", json={"route_id": rid}).status_code == 200
    same = c.get(f"/api/routes/{rid}/compare?clips={CID},c_0000cc02").json()
    assert same["comparison"]["caution"] is None or "basis" not in same["comparison"]["caution"]["causes"]
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 1.0, "end_s": 8.0})
    r = c.get(f"/api/routes/{rid}/compare?clips={CID},c_0000cc02").json()
    a = r["clips"][0]
    assert a["basis"] == "corrected_window" and a["corrected_by_you"] and r["clips"][1]["basis"] == "whole_clip"
    hv = {m["id"]: m["value"] for m in _hl(c)["measures"]}
    assert all(m["value"] == hv[m["id"]] for m in a["measures"])
    warn = [x["text"] for x in r["comparison"]["caution"]["lines"] if x["id"] == "basis"]       # D-102: one line of the one caution
    assert len(warn) == 1 and "different bases" in warn[0] and "1 s to 8 s" in warn[0]
    assert r["comparison"]["a"]["basis"] == "corrected_window" and r["comparison"]["b"]["basis"] == "whole_clip"
    assert d2.exists()


def test_a_window_too_short_keeps_the_whole_clip_headline_and_says_why(hc):
    c = hc
    c.put(f"/api/clips/{CID}/corrections/window", json={"start_s": 5.0, "end_s": 5.05})
    h = _hl(c)
    assert h["basis"] == "whole_clip" and h["corrected_by_you"] is False and "too close together" in h["unavailable_reason"]
