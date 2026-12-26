"""Job 3 main flows (synthetic only): the draft climb window rule (phase 2) and the read-only extras endpoints."""
from __future__ import annotations

import numpy as np

from app.backend import climb_window as cw
from app.tests.backend.test_api import done_clip

CUT = {"h_off": 0.1, "n_stay": 30, "d_pair": 0.2, "n_hold": 7, "q_top": 0.1, "n_ref": 30, "edge_frac": 0.99}


def _climb(n=300, together_from=260, feet=True):
    """A synthetic climb, torso 100 px, picture 1000 px tall: standing until frame 60, then the feet rise 600 px by frame 250
    and stay; hips 200 px above the feet; wrists 300 px above the hips, 80 px apart, 5 px apart from `together_from` on."""
    t = np.arange(n)
    ankle = np.where(t < 60, 900.0, np.maximum(300.0, 900.0 - (t - 60) * 600.0 / 190.0))
    nan = np.full(n, np.nan)
    pos = {"left_ankle": np.c_[np.full(n, 480.0), ankle if feet else nan], "right_ankle": np.c_[np.full(n, 520.0), ankle if feet else nan],
           "left_hip": np.c_[np.full(n, 480.0), ankle - 200], "right_hip": np.c_[np.full(n, 520.0), ankle - 200]}
    gap = np.where(t >= together_from, 5.0, 80.0)
    pos["left_wrist"] = np.c_[500 - gap / 2, ankle - 500]
    pos["right_wrist"] = np.c_[500 + gap / 2, ankle - 500]
    box = np.c_[np.full(n, 400.0), ankle - 700, np.full(n, 600.0), ankle + 20]
    return {"n": n, "pos": pos, "box": box}


def test_climb_window_rule_on_a_synthetic_climb():
    w = cw.window(_climb(), 1000, 100.0, CUT)
    # START: the first frame the lower foot is more than 0.1 torso (10 px) above the floor and stays off for 30 frames
    assert w["status"] == "ok" and w["start"] == 64 and w["start_detail"]["floor_y"] == 900.0
    assert w["ends"]["A"] == 250                 # hips highest from frame 250 (first such frame)
    assert w["ends"]["B"] == 260                 # wrists together (<= 0.2 torso) and at the top, for 7 frames
    assert w["ends"]["C"] == 299


def test_climb_window_without_feet_falls_back_to_the_whole_clip():
    w = cw.window(_climb(feet=False), 1000, 100.0, CUT)
    assert w["status"] == "no_start" and w["start"] is None and w["reason"] == "feet_never_in_frame"
    assert "whole clip" in cw.REASON_TEXT[w["reason"]]


def test_job3_endpoints_on_the_synthetic_clip(client, video_file):
    cid = done_clip(client, video_file)
    r = client.get(f"/api/clips/{cid}/climb-window")
    assert r.status_code == 200
    v = r.json()
    assert v["draft"] is True and v["exploratory"] is True and v["status"] in ("ok", "no_start")
    assert set(v["ends"]) == {"A", "B", "C"} and v["ends"]["C"]["frame"] == 59
    assert (v["status"] == "no_start") == (v["message"] is not None)
    rel = client.get(f"/api/clips/{cid}/reliability").json()
    assert [g["id"] for g in rel["groups"]] == ["hips", "shoulders", "left_hand", "right_hand", "left_foot", "right_foot"]
    assert all(sum(g["frames"].values()) == 60 for g in rel["groups"])
    assert client.get("/api/clips/c_00000000/climb-window").status_code == 404
