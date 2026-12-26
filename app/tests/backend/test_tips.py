"""Tips job (synthetic only): the one pause list (phase 1), cut-offs in seconds (phase 2), the raw pause-count comparison
(phase 3), the cut-down observations (phase 4) and Things to try (phase 5). Clip folders are written by hand here
("source": "synthetic"): a figure whose hips hold still at one place for 4 s, jump, and hold still at another for 4 s, so
the two pauses TOUCH (the case that made IMG_2416's text say 4 and its chart show 3)."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from app.backend import climb_window as cw
from app.backend import comparison, observations, paths, pauses, pdf_charts, pdf_report, rechain, run_clip, tips
from app.tests.backend.test_job3 import CUT, _climb

FPS = 10.0
OFF = {"nose": (0, -90), "left_eye": (-4, -94), "right_eye": (4, -94), "left_ear": (-8, -90), "right_ear": (8, -90),
       "left_shoulder": (-15, -60), "right_shoulder": (15, -60), "left_elbow": (-22, -35), "right_elbow": (22, -35),
       "left_wrist": (-24, -10), "right_wrist": (24, -10), "left_hip": (-10, 0), "right_hip": (10, 0),
       "left_knee": (-11, 40), "right_knee": (11, 40), "left_ankle": (-12, 80), "right_ankle": (12, 80)}


def _pelvis_path(n: int = 100, touching: bool = True) -> np.ndarray:
    """Moving 0-9, still at A 10-49, (touching: jump to B at 50 | else: moving 50-59) still at B, moving at the end."""
    x = np.zeros(n)
    x[:10] = 100 + 30 * np.arange(10)
    x[10:50] = 400.0
    if touching:
        x[50:90] = 440.0
        x[90:] = 440 + 30 * np.arange(1, n - 89)
    else:
        x[50:60] = 400 + 30 * np.arange(1, 11)
        x[60:95] = 700.0
        x[95:] = 700 + 30 * np.arange(1, n - 94)
    return np.c_[x, np.full(n, 500.0)]


def write_clip(root: Path, cid: str, path: np.ndarray, *, name="SYNTH.MOV", checks=None, route_id=None, created="2026-12-26T10:00:00Z") -> Path:
    """A done clip folder from a pelvis path: frames.csv (all body points seen), measures.json from the frozen chain,
    the plateau column from plateau_stops (as run_clip writes it), checks.json, clip.json."""
    n = len(path)
    d = root / "clips" / cid
    d.mkdir(parents=True)
    rows = []
    for t in range(n):
        px, py = path[t]
        r = {"frame_idx": t, "t_s": f"{t / FPS:.4f}", "climber_found": 1, "n_person_boxes": 1,
             "box_x1": f"{px - 40:.2f}", "box_y1": f"{py - 110:.2f}", "box_x2": f"{px + 40:.2f}", "box_y2": f"{py + 90:.2f}"}
        for j in run_clip.COCO17:
            ox, oy = OFF[j]
            r.update({f"{j}_x": f"{px + ox:.2f}", f"{j}_y": f"{py + oy:.2f}", f"{j}_conf": "0.9", f"{j}_tier": 0})
        r.update(com_x="", com_y="", pelvis_x=f"{px:.2f}", pelvis_y=f"{py:.2f}", pelvis_speed_torso_per_s="", state="unknown",
                 state_raw="unknown", state_unknown_reason="", plateau=0)
        rows.append(r)
    cols = run_clip.frames_columns()

    def dump():
        with open(d / "frames.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    dump()
    clip = run_clip.new_record(cid, name, "synthetic", created)
    clip.update(state="done", stage=None, progress=1.0, settings_used=run_clip.load_settings_used("male"),
                video={"width": 1000, "height": 1000, "fps": FPS, "n_frames": n, "duration_s": n / FPS, "rotation_deg_applied": 0,
                       "codec_in": "h264", "coordinate_space": "upright_pixels"})
    clip["attempt"]["route_id"] = route_id
    paths.write_json_atomic(d / "clip.json", clip)
    filled = rechain.build_filled(rechain.read_frames(d / "frames.csv"), FPS)
    import absolute_immobility as ai
    pl = ai.plateau_stops(filled, 0.35, 3)
    sp = ai.pelvis_speed(filled).speed
    for a, b, _ in pl.plateaus:
        for t in range(a, b + 1):
            rows[t]["plateau"] = 1
    for t in range(n):
        rows[t]["pelvis_speed_torso_per_s"] = "" if sp[t] is None else f"{sp[t]:.4f}"
    dump()
    paths.write_json_atomic(d / "measures.json", {"schema_version": "0.1", "measures": rechain.chain_measures(filled)})
    paths.write_json_atomic(d / "checks.json", checks if checks is not None else [
        {"id": "climber_found", "label": "Climber found", "result": "info", "value": 1.0, "detail": "Climber found in 100% of frames."}])
    if not (root / "settings.json").exists():
        paths.write_json_atomic(root / "settings.json", {"schema_version": "0.1", "sex": "male"})
    return d


@pytest.fixture()
def root(data_dir) -> Path:
    (data_dir / "clips").mkdir(exist_ok=True)
    return data_dir


def _value(d: Path, mid: str):
    return next(m["value"] for m in paths.load_json(d / "measures.json")["measures"] if m["id"] == mid)


# ---------------------------------------------------------------- phase 1: one pause count everywhere
def test_touching_pauses_are_two_in_the_list_but_one_run_of_the_flag_column(root):
    d = write_clip(root, "c_0000aa01", _pelvis_path())
    pl = pauses.pause_list(d)
    assert pl["status"] == "ok" and pl["count"] == 2 == pl["stored_count"] == _value(d, "plateau_count")
    assert pl["pauses"][0]["last"] + 1 == pl["pauses"][1]["first"], "the two pauses touch"
    flags = pdf_charts.read_frames(d / "frames.csv")["plateau"]
    assert len([r for r in pdf_charts.runs(flags) if r[2]]) == 1, "the 0/1 column merges them (the old cause)"


def test_pause_count_is_equal_in_text_caption_table_and_chart_bands(root):
    """Phase 1: the count in the text, the caption, the table and the number of bands on the chart are equal."""
    d = write_clip(root, "c_0000aa02", _pelvis_path())
    n = pauses.pause_list(d)["count"]
    obs = observations.build(d)["sentences"][0]
    assert obs["count"] == n and len(obs["items"]) == n and obs["text"].startswith(f"{n} pauses")
    fr = pdf_charts.read_frames(d / "frames.csv")
    drawing, bands = pdf_charts.hip_speed_chart(fr, FPS, 10.0, 400, 200, pauses.pause_list(d)["pauses"])
    assert len(bands) == n
    labels = [s.text for g in drawing.contents for s in getattr(g, "contents", []) if type(s).__name__ == "String"]
    assert [x for x in labels if x.isdigit()] == [str(k) for k in range(1, n + 1)], "one numbered band per pause"
    pdf = pdf_report.build_for_clip(d)
    if not shutil.which("mutool"):
        pytest.skip("mutool not installed: the PDF text could not be read")
    text = subprocess.run(["mutool", "draw", "-q", "-F", "txt", "-o", "-", str(pdf)], capture_output=True, text=True).stdout
    flat = " ".join(text.split())
    assert f"The {n} hatched, numbered bands are the {n} pauses of 3 s or more (Table 1)" in flat
    assert f"Table 1. The {n} pauses of 3 s or more" in flat
    assert f"there were {n} pauses of 3 s or more" in flat
    table = flat[flat.index("Table 1. The"):flat.index("Timeline")]
    assert len(re.findall(r"\b\d+ \d+\.\d \d+\.\d \d+\.\d\b", table)) == n, "one table row per pause"
    head = flat[flat.index("Headline numbers"):flat.index("Time the app could not judge")]
    assert f"Pauses of 3 seconds or more {n}" in head


def test_pause_endpoint_and_front_end_source(client, root):
    d = write_clip(root, "c_0000aa03", _pelvis_path())
    r = client.get("/api/clips/c_0000aa03/pauses")
    assert r.status_code == 200 and r.json()["count"] == 2 and [p["n"] for p in r.json()["pauses"]] == [1, 2]
    src = (paths.FRONTEND_DIR / "js/pages/review.js").read_text()
    assert "pl.pauses.map((p) => ({ a: p.start_s, b: p.end_s, n: p.n }))" in src, "the review chart draws one band per listed pause"
    assert d.exists()


# ---------------------------------------------------------------- phase 2: cut-offs in seconds
def test_climb_window_cutoffs_in_seconds_give_frames_from_the_clip_frame_rate():
    cut = paths.load_json(paths.CONFIG_DIR / "climb_window.json")
    assert {"n_stay_s", "n_hold_s", "n_ref_s"} <= set(cut) and not ({"n_stay", "n_hold", "n_ref"} & set(cut))
    f30 = cw.frame_cutoffs(cut, 30.0)
    assert (f30["n_stay"], f30["n_hold"], f30["n_ref"]) == (120, 12, 30), "unchanged at 30 fps"
    f10 = cw.frame_cutoffs(cut, 10.0)
    assert (f10["n_stay"], f10["n_hold"], f10["n_ref"]) == (40, 4, 10), "a 10 fps clip waits as long, not three times longer"
    assert cw.frame_cutoffs(CUT, 10.0) == CUT, "an old frame-count config is read as it is"
    sec = {**{k: v for k, v in CUT.items() if k not in ("n_stay", "n_hold", "n_ref")}, "n_stay_s": 1.0, "n_hold_s": 0.7, "n_ref_s": 1.0}
    assert cw.window(_climb(), 1000, 100.0, cw.frame_cutoffs(sec, 30.0)) == cw.window(_climb(), 1000, 100.0, CUT)
    assert cw.to_frames(0.01, 30) == 1 and cw.to_frames(3.9971, 29.945) == 120


# ---------------------------------------------------------------- phase 3: pause count has no usable "similar" band
def test_route_comparison_shows_the_two_pause_counts_and_the_raw_difference_only(root):
    a = write_clip(root, "c_0000aa04", _pelvis_path(touching=True), name="A.MOV")
    b = write_clip(root, "c_0000aa05", _pelvis_path(n=60, touching=True)[:60], name="B.MOV")
    ca, cb = _value(a, "plateau_count"), _value(b, "plateau_count")
    assert ca != cb
    s = next(x for x in comparison.build(a, b)["sentences"] if x["measure_id"] == "plateau_count")
    assert s["verdict"] == "raw"
    assert f"{ca} in A.MOV" in s["text"] and f"{cb} in B.MOV" in s["text"] and f"a raw difference of {abs(ca - cb)}" in s["text"]
    assert "similar" not in s["text"] and "higher" not in s["text"] and "lower" not in s["text"]
    assert "measures only pose noise" in s["text"] and "does not say if this difference is real" in s["text"]
    same = next(x for x in comparison.build(a, a)["sentences"] if x["measure_id"] == "plateau_count")
    assert same["verdict"] == "raw" and "similar" not in same["text"], "equal counts are not called similar either"


# ---------------------------------------------------------------- phase 4: observations
def test_generic_observation_sentences_are_gone_and_the_pause_line_is_numbered(root):
    d = write_clip(root, "c_0000aa06", _pelvis_path())
    out = observations.build(d)
    assert [s["id"] for s in out["sentences"]] == ["pauses"]
    items = out["sentences"][0]["items"]
    assert [i["n"] for i in items] == [1, 2] and all(i["jump_to_s"] == i["time_range_s"][0] for i in items)
    assert items[0]["text"].startswith("Pause 1: 1.0 s to ")
    assert out["about"] is None, "nothing wrong, no About line"
    W = paths.load_json(observations.CONFIG)
    user = json.dumps({k: v for k, v in W.items() if not k.startswith("_") and k != "worth_mentioning"})
    for gone in ("could judge", "calmer moments", "typical hip speed", "one measured moment in ten"):
        assert gone not in user, gone
    assert not hasattr(observations, "TEMPLATES"), "the job 3 templates are deleted"


def test_about_line_names_warnings_and_body_parts_over_the_cut(root):
    chk = [{"id": "empty_wall_start", "label": "Empty wall at the start", "result": "warn", "value": None, "detail": "x"}]
    d = write_clip(root, "c_0000aa07", _pelvis_path(), checks=chk)
    about = observations.build(d)["about"]
    assert about["text"] == "About this clip: this input check warned: Empty wall at the start."
    rel = {"n_frames": 100, "groups": [{"id": "left_hand", "frames": {"seen": 90, "filled": 6, "not_estimated": 4},
                                        "seconds": {"seen": 9.0, "filled": 0.6, "not_estimated": 0.4}}]}
    W = {**paths.load_json(observations.CONFIG), "worth_mentioning": {"cut": 0.05}}
    line = observations.about_line(rel, [], W)
    assert line["text"] == ("About this clip: your left hand was filled across a gap for 0.6 s and not estimated for 0.4 s. "
                            "Results that need this body point may be less reliable.")
    assert observations.about_line(rel, [], {**W, "worth_mentioning": {"cut": 0.2}}) is None, "under the cut: not mentioned"


# ---------------------------------------------------------------- phase 5: Things to try
def test_r1_features_the_longest_pause_and_never_restates_only_numbers(root):
    d = write_clip(root, "c_0000aa08", _pelvis_path(touching=False))
    t = tips.build(d)
    r1 = next(c for c in t["main"] if c["rule_id"] == "R1")
    longest = max(pauses.pause_list(d)["pauses"], key=lambda p: p["duration_s"])
    assert r1["saw"][0] == f"You paused for {longest['duration_s']:.1f} s at {longest['start_s']:.1f} s."
    assert r1["try"].startswith("A common tip is to plan the next move") and "You could try" in r1["try"]
    assert r1["evidence"]["text"] == "A common tip, unverified" and r1["status"] == "exploratory"
    assert "one study on other climbers" in r1["limits"]
    assert r1["rule_id"] and r1["decision_refs"] and r1["time_range_s"] == [round(longest["start_s"], 2), round(longest["end_s"], 2)]
    for c in t["main"] + t["more"]:
        assert c["try"] and c["limits"] and c["evidence"]["text"], "every card has an experiment line, evidence and limits"


def test_r1_comparison_form_with_another_attempt_on_the_route(client, root):
    write_clip(root, "c_0000aa09", _pelvis_path(), name="ONE.MOV", route_id="r_0000aa00", created="2026-12-25T10:00:00Z")
    write_clip(root, "c_0000aa10", _pelvis_path(touching=False), name="TWO.MOV", route_id="r_0000aa00", created="2026-12-26T10:00:00Z")
    paths.write_json_atomic(root / "routes.json", [{"id": "r_0000aa00", "name": "R", "grade": None, "clip_ids": ["c_0000aa09", "c_0000aa10"]}])
    r = client.get("/api/clips/c_0000aa09/tips").json()
    r1 = next(c for c in r["main"] if c["rule_id"] == "R1")
    assert "Your other attempt on this route, TWO.MOV (26 Dec 2026), had 2 pauses of 3 s or more. This clip had 2, a raw difference of 0." in r1["saw"]
    assert any("measures only pose noise" in x for x in r1["saw"])
    assert paths.load_json(paths.CONFIG_DIR / "comparison_wording.json")["always"][0] in r1["saw"], "the practice-effect line"
    assert r["show"] is True


def test_r15_empty_wall_text_and_filming_label(root):
    chk = [{"id": "empty_wall_start", "label": "Empty wall at the start", "result": "warn", "value": None, "detail": "x"}]
    t = tips.build(write_clip(root, "c_0000aa11", _pelvis_path(), checks=chk))
    c = next(c for c in t["main"] if c["card_id"] == "R15.empty_wall_start")
    assert c["try"] == "Start recording with about 5 s of empty wall so the app can find the holds."
    assert c["about"] == "filming" and c["limits"].startswith("This is about filming, not climbing.")
    assert t["main"][0]["card_id"] == "R15.empty_wall_start", "mechanical argument ranks above a common tip"


def test_r6_and_r7_fire_from_their_cuts_and_stay_silent_when_the_camera_warned(root, monkeypatch):
    d = write_clip(root, "c_0000aa12", _pelvis_path())
    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R6_min_s"]["value"] = 1e9
    T["cutoffs"]["R7_cut"]["value"] = -1.0
    monkeypatch.setattr(tips.paths, "load_json", lambda p, _orig=paths.load_json: T if Path(p) == tips.CONFIG else _orig(p))
    monkeypatch.setattr(tips.clip_extras, "climb_window_view", lambda _d: {"status": "ok", "start": {"frame": 20, "t_s": 2.0}})
    t = tips.build(d)
    assert "R6" in [c["rule_id"] for c in t["main"]]
    r7 = [c for c in t["more"] if c["rule_id"] == "R7"]
    assert r7 and "R7" not in [c["rule_id"] for c in t["main"]], "R7 shows in the drop-down only"
    assert t["main"][[c["rule_id"] for c in t["main"]].index("R6")]["saw"] == ["You left the floor 2.0 s after the app first found you, at 2.0 s."]
    cam = [{"id": "camera_motion", "label": "Camera motion", "result": "warn", "value": 0.2, "detail": "x"}]
    paths.write_json_atomic(d / "checks.json", cam)
    t2 = tips.build(d)
    ids = [c["rule_id"] for c in t2["main"] + t2["more"]]
    assert "R6" not in ids and "R7" not in ids and "R15" in ids


def test_at_most_three_main_cards_and_the_rest_in_the_drop_down(root):
    chk = [{"id": k, "label": k.replace("_", " ").capitalize(), "result": "warn", "value": v, "detail": "x"}
           for k, v in (("empty_wall_start", None), ("upright", 88.0), ("frame_rate", 10.0), ("picture_size", 540))]
    t = tips.build(write_clip(root, "c_0000aa13", _pelvis_path(), checks=chk))
    assert len(t["main"]) == 3 and len(t["main"]) + len(t["more"]) == 5
    assert t["more"][-1]["rule_id"] == "R1", "the common tip ranks below the four mechanical cards"


def test_empty_state_and_hidden_hold_rules():
    T = paths.load_json(tips.CONFIG)
    assert T["empty_text"] == "Nothing stood out in this clip."
    hidden = {r["id"]: r for r in T["rules"] if r["status"] != "active"}
    assert set(hidden) == {"R2", "R3", "R4", "R5", "R8", "R11", "R13"}
    assert all(r["status"] == "hidden until contacts pass the check" for r in hidden.values())
    for r in T["rules"]:
        if r["status"] == "active":
            assert {"id", "trigger", "measures", "decision_refs", "evidence", "where"} <= set(r) and r["where"] in ("main", "dropdown")
            assert r["evidence"] in T["evidence_labels"]
    for k in ("R6_min_s", "R7_cut"):
        assert T["cutoffs"][k]["provisional"] is True and T["cutoffs"][k]["validated"] is False


def test_tips_switch_hides_the_section(client, root):
    write_clip(root, "c_0000aa14", _pelvis_path())
    assert client.get("/api/clips/c_0000aa14/tips").json()["show"] is True
    client.put("/api/settings", json={"show_observations": False})
    assert client.get("/api/clips/c_0000aa14/tips").json()["show"] is False
