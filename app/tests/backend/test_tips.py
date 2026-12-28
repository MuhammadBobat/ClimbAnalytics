"""Tips job and its follow-up (synthetic only). Kept from the tips job: the one span list (two spans that touch stay two),
cut-offs in seconds, the raw comparison wording. Follow-up: R15 removed and filming problems shown as warnings only (item 1),
the Body points seen panel replaced by body-point warnings (item 2), R7 retired (item 3), pauses hidden and R1 suspended with
the spans kept in the export as hips_still_spans (item 4), the author's label file (item 5). Clip folders are written by hand
here ("source": "synthetic"): a figure whose hips hold still at one place for 4 s, jump, and hold still at another for 4 s,
so the two spans TOUCH (the case that made IMG_2416's text say 4 and its chart show 3)."""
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
from app.backend import clip_extras, comparison, measure_rows, observations, paths, pauses, pdf_charts, pdf_report, rechain, run_clip, tips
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


def write_clip(root: Path, cid: str, path: np.ndarray, *, name="SYNTH.MOV", checks=None, route_id=None, created="2026-12-26T10:00:00Z",
               gap=None) -> Path:
    """A done clip folder from a pelvis path: frames.csv (all body points seen, except `gap` = (joint, first, last): that
    joint not estimated, tier 3, on those frames), measures.json from the frozen chain, the plateau column from
    plateau_stops (as run_clip writes it), checks.json, clip.json."""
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
        if gap and gap[1] <= t <= gap[2]:
            r.update({f"{gap[0]}_x": "", f"{gap[0]}_y": "", f"{gap[0]}_conf": "0.1", f"{gap[0]}_tier": 3})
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


def _pdf_text(d: Path) -> str:
    pdf = pdf_report.build_for_clip(d)
    if not shutil.which("mutool"):
        pytest.skip("mutool not installed: the PDF text could not be read")
    return " ".join(subprocess.run(["mutool", "draw", "-q", "-F", "txt", "-o", "-", str(pdf)], capture_output=True, text=True).stdout.split())


# ---------------------------------------------------------------- the one span list (tips job, phase 1), kept as data
def test_touching_spans_are_two_in_the_list_but_one_run_of_the_flag_column(root):
    d = write_clip(root, "c_0000aa01", _pelvis_path())
    sp = pauses.hips_still_spans(d)
    assert sp["status"] == "ok" and sp["count"] == 2 == _value(d, "plateau_count") and sp["shown"] is False
    assert sp["spans"][0]["last"] + 1 == sp["spans"][1]["first"], "the two spans touch"
    flags = pdf_charts.read_frames(d / "frames.csv")["plateau"]
    assert len([r for r in pdf_charts.runs(flags) if r[2]]) == 1, "the 0/1 column merges them (the old cause)"


# ---------------------------------------------------------------- follow-up item 4: pauses hidden, data kept as hips_still_spans
def test_pdf_shows_no_pause_band_caption_table_count_or_time(root):
    d = write_clip(root, "c_0000aa02", _pelvis_path())
    fr = pdf_charts.read_frames(d / "frames.csv")
    drawing, bands = pdf_charts.hip_speed_chart(fr, FPS, 10.0, 400, 200, [])
    assert bands == [], "an empty list draws no band"
    flat = _pdf_text(d)
    for gone in ("hatched", "Table 1.", "pauses of 3 s or more", "Pauses of 3 seconds or more", "Time in pauses", "In a pause",
                 "Body points seen", "Written observations", "About this clip"):
        assert gone not in flat, gone
    assert "The pause measure is being checked, so this report shows no pauses." in flat
    head = flat[flat.index("Headline numbers"):flat.index("Charts: page")]
    assert "Pause" not in head


def test_spans_endpoint_csv_name_and_review_source(client, root):
    write_clip(root, "c_0000aa03", _pelvis_path())
    r = client.get("/api/clips/c_0000aa03/hips-still-spans")
    assert r.status_code == 200 and r.json()["name"] == "hips_still_spans" and [p["n"] for p in r.json()["spans"]] == [1, 2]
    assert client.get("/api/clips/c_0000aa03/pauses").status_code == 404, "the old pause endpoint is gone"
    csv_text = client.get("/api/clips/c_0000aa03/export/csv").text
    header = csv_text.splitlines()[0].split(",")
    assert "hips_still_spans" in header and "plateau" not in header
    assert sum(int(row.split(",")[header.index("hips_still_spans")]) for row in csv_text.splitlines()[1:]) == 80, "the span frames are kept"
    src = (paths.FRONTEND_DIR / "js/pages/review.js").read_text()
    assert "bands: []" in src and "section('Body points seen'" not in src and "section('Written observations'" not in src and "api.observations" not in src


def test_pause_measures_are_hidden_from_lists_and_the_comparison(root):
    cat = paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")
    assert measure_rows.hidden_ids(cat) == {"plateau_count", "plateau_total_s", "plateau_share_of_clip"}
    a = write_clip(root, "c_0000aa04", _pelvis_path(), name="A.MOV")
    ms = paths.load_json(a / "measures.json")["measures"]
    shown = {r["m"]["id"] for g in measure_rows.grouped(ms, cat) for r in g["rows"]}
    assert shown and not (shown & measure_rows.hidden_ids(cat)), "kept in measures.json, not in the shown list"
    assert {"plateau_count", "plateau_total_s"} <= {m["id"] for m in ms}
    b = write_clip(root, "c_0000aa05", _pelvis_path(n=60)[:60], name="B.MOV")
    assert not [x for x in comparison.build(a, b)["sentences"] if x["measure_id"].startswith("plateau")]


def test_raw_pause_count_wording_is_kept_for_when_the_measure_returns(root, monkeypatch):
    a = write_clip(root, "c_0000aa06", _pelvis_path(touching=True), name="A.MOV")
    b = write_clip(root, "c_0000aa07", _pelvis_path(n=60, touching=True)[:60], name="B.MOV")
    monkeypatch.setattr(comparison.measure_rows, "hidden_ids", lambda _c: set())
    ca, cb = _value(a, "plateau_count"), _value(b, "plateau_count")
    s = next(x for x in comparison.build(a, b)["sentences"] if x["measure_id"] == "plateau_count")
    assert s["verdict"] == "raw" and f"a raw difference of {abs(ca - cb)}" in s["text"] and "similar" not in s["text"]


def test_observations_are_switched_off_with_the_reason(client, root):
    d = write_clip(root, "c_0000aa08", _pelvis_path())
    out = observations.build(d)
    assert out["sentences"] == [] and out["about"] is None and set(out["suspended"]) == {"pauses", "about_clip"}
    r = client.get("/api/clips/c_0000aa08/observations").json()
    assert r["sentences"] == [] and r["about"] is None and "suspended" in r


# ---------------------------------------------------------------- cut-offs in seconds (tips job, phase 2)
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


# ---------------------------------------------------------------- follow-up item 2: body-point warnings
def test_body_point_warning_fires_only_on_a_long_gap_and_shows_at_the_top(client, root):
    cfg = paths.load_json(clip_extras.BODY_WARNING_CONFIG)
    assert cfg["cut_s"] is not None and cfg["provisional"] is True and cfg["validated"] is False
    long_gap = int(cfg["cut_s"] * FPS) + 3                  # longer than the cut, in this clip's frames
    d = write_clip(root, "c_0000aa09", _pelvis_path(), gap=("left_wrist", 20, 20 + long_gap - 1))
    rel = clip_extras.reliability_view(d)
    w = rel["body_warnings"]
    assert [x["group"] for x in w] == ["left_hand"] and w[0]["label"] == "Left hand not seen for a while"
    assert w[0]["detail"].startswith(f"The app could not see this body point for {long_gap / FPS:.1f} s in a row, from 2.0 s")
    lg = {g["id"]: g for g in rel["longest_gaps"]}
    assert lg["left_hand"]["frames"] == long_gap and lg["right_hand"]["frames"] == 0
    flat = _pdf_text(d)
    front = flat[:flat.index("Headline numbers")]
    assert "Warnings: 1" in front and "Left hand not seen for a while" in front
    short = write_clip(root, "c_0000aa10", _pelvis_path(), gap=("left_wrist", 20, 21))
    assert clip_extras.reliability_view(short)["body_warnings"] == [], "a short gap gives no warning"


# ---------------------------------------------------------------- follow-up items 1, 3, 4: which rules can fire
def test_rule_statuses_and_retired_cut():
    T = paths.load_json(tips.CONFIG)
    st = {r["id"]: r["status"] for r in T["rules"]}
    assert st["R6"] == "hidden pending a hold-based start", "R6 is hidden pending a hold-based start (D-075, D-088, D-094)"
    assert not [r for r in T["rules"] if r.get("status") == "active"], "no rule can show a card (D-093)"
    assert st["R1"] == "hidden until the pause measure is evaluated"
    assert st["R7"] == "retired, to return per move"
    assert st["R15"].startswith("removed") and "items" not in next(r for r in T["rules"] if r["id"] == "R15"), "no filming wording left"
    assert all(st[k] == "hidden until contacts pass the check" for k in ("R2", "R3", "R4", "R5", "R8", "R11", "R13"))
    assert T["cutoffs"]["R7_cut"]["value"] is None and T["cutoffs"]["R7_cut"]["retired_value"] == 0.1871
    assert T["cutoffs"]["R6_min_s"]["provisional"] is True and T["cutoffs"]["R6_min_s"]["validated"] is False
    assert T["empty_text"] == "Nothing stood out in this clip."
    for r in T["rules"]:
        if r["status"] == "active":
            assert {"id", "trigger", "measures", "decision_refs", "evidence", "where"} <= set(r) and r["evidence"] in T["evidence_labels"]


def test_no_pause_pacing_or_filming_card_even_when_their_triggers_hold(root, monkeypatch):
    chk = [{"id": k, "label": k.replace("_", " ").capitalize(), "result": "warn", "value": v, "detail": "x"}
           for k, v in (("empty_wall_start", None), ("upright", 88.0), ("frame_rate", 10.0))]
    d = write_clip(root, "c_0000aa11", _pelvis_path(touching=False), checks=chk, gap=("left_ankle", 5, 40))
    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R7_cut"]["value"] = -1.0                  # would fire on any clip if R7 still ran
    monkeypatch.setattr(tips.paths, "load_json", lambda p, _orig=paths.load_json: T if Path(p) == tips.CONFIG else _orig(p))
    t = tips.build(d)
    cards = t["main"] + t["more"]
    assert not [c for c in cards if c["rule_id"] in ("R1", "R7", "R15")]
    assert not [c for c in cards if c["about"] == "filming"]
    text = json.dumps(cards)
    for word in ("filming", "recording", "paused", "pace"):
        assert word not in text, word
    assert set(t["hidden_rules"]) >= {"R1", "R7", "R15"}


def test_r6_fires_from_its_cut_and_stays_silent_when_the_camera_warned(root, monkeypatch):
    d = write_clip(root, "c_0000aa12", _pelvis_path())
    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R6_min_s"]["value"] = 1e9
    next(r for r in T["rules"] if r["id"] == "R6")["status"] = "active"     # the rule code, switched on in this copy only
    monkeypatch.setattr(tips.paths, "load_json", lambda p, _orig=paths.load_json: T if Path(p) == tips.CONFIG else _orig(p))
    monkeypatch.setattr(tips.clip_extras, "climb_window_view", lambda _d: {"status": "ok", "start": {"frame": 20, "t_s": 2.0}})
    t = tips.build(d)
    assert [c["rule_id"] for c in t["main"]] == ["R6"] and t["more"] == []
    assert t["main"][0]["saw"] == ["You left the floor 2.0 s after the app first found you, at 2.0 s."]
    assert t["main"][0]["decision_refs"] and t["main"][0]["time_range_s"] == [0.0, 2.0]
    paths.write_json_atomic(d / "checks.json", [{"id": "camera_motion", "label": "Camera motion", "result": "warn", "value": 0.2, "detail": "x"}])
    t2 = tips.build(d)
    assert t2["main"] == [] and t2["more"] == []


def test_tips_switch_hides_the_section(client, root):
    write_clip(root, "c_0000aa14", _pelvis_path())
    assert client.get("/api/clips/c_0000aa14/tips").json()["show"] is True
    client.put("/api/settings", json={"show_observations": False})
    assert client.get("/api/clips/c_0000aa14/tips").json()["show"] is False


# ---------------------------------------------------------------- follow-up item 5: the author's labels
def test_label_file_holds_the_author_labels_for_img_2416_only():
    # ui-tidy-1228-fix: the fixed committed copy, not the live labels file (the author may be labelling)
    L = json.loads((Path(__file__).resolve().parent / "fixtures" / "own_clips_v0.json").read_text())
    by = {c["clip"]: c for c in L["clips"]}
    assert set(by) >= {"IMG_2412.MOV", "IMG_2416.MOV", "IMG_2417.MOV", "IMG_2419.MOV", "IMG_2420.MOV"}   # job 6: more clips may be labelled
    c = by["IMG_2416.MOV"]
    assert (c["start_s"], c["end_s"]) == (1.1, 25.4)
    assert [(p["n"], p["real"]) for p in c["pauses"]] == [(1, False), (2, False), (3, False), (4, False)], "revised 2026-12-27 (post hoc)"
    assert c["events"] == [{"t_s": 7.4, "limb": "right_hand", "event": "moves to a new hold", "added": "2026-12-27, post hoc"}]
    assert L["revisions"][0]["post_hoc"] is True
    assert all(by[k].get("start_s") is None and by[k].get("pauses") == [] for k in by if k != "IMG_2416.MOV"), "v0 fields left for the author (job 6 labels go in labellings)"
    assert "different hold" in L["pause_definition"]


def test_r6_hidden_every_clip_shows_the_empty_text(root, monkeypatch):
    """Labelling job 6 (D-075 update, D-093, D-094): with the real tips.json no card fires, even where R6's trigger holds."""
    d = write_clip(root, "c_0000aa19", _pelvis_path())
    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R6_min_s"]["value"] = 1e9                 # R6's trigger would hold on any clip
    monkeypatch.setattr(tips.paths, "load_json", lambda p, _orig=paths.load_json: T if Path(p) == tips.CONFIG else _orig(p))
    monkeypatch.setattr(tips.clip_extras, "climb_window_view", lambda _d: {"status": "ok", "start": {"frame": 20, "t_s": 2.0}})
    t = tips.build(d)
    assert t["main"] == [] and t["more"] == []
    assert t["empty_text"] == "Nothing stood out in this clip."
    assert "R6" in t["hidden_rules"]
