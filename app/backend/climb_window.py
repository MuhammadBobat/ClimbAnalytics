"""Climb window from pose only, DRAFT and exploratory (job 3, phase 2; plan step 3.6; the same rule shape as DECISIONS.md
D-058, with every cut-off re-derived from the own clips only, app/config/climb_window.json, OD-25).

Read from frames.csv (positions that exist are observed or filled across a gap, D-030; none on tier 3 or 4 frames).
Image y grows downward, so "higher" means a smaller y. A fixed, square-on camera is assumed (D-008): only then is image y
a height above the floor. Units: torso lengths (the clip torso of absolute_immobility.torso_length, D-036) and frames.

START: the first frame of the first run of `n_stay` frames in which both ankles have a position, the person box does not
touch the bottom edge of the picture (box bottom below `edge_frac` of the picture height), and the lower ankle is more than
`h_off` torso lengths above the floor: both feet visible and off the floor, and staying off. Floor = median image y of the
lower ankle over the first `n_ref` frames with both feet in frame (so if the feet are out of frame at the start, the rule
waits until they appear), then re-estimated from the `n_ref` in-frame frames just before the START found, until it no longer
changes (at most 10 passes; the fixed point of evaluation/3.6_climb_window/rule.py find_start).
END candidates, all shown, none chosen:
  A  the first frame after START at the highest point the hips reach (smallest hip-midpoint y);
  B  the first frame of the first run of `n_hold` frames after START in which the two wrists are at most `d_pair` torso
     lengths apart and their mean height is in the top `q_top` share of the clip's wrist heights after START;
  C  the last frame of the clip.
No START: when the feet are never in frame for `n_ref` frames, or no run of `n_stay` off-floor frames exists. The window
is then the whole clip and the reason is given in plain words.
"""
from __future__ import annotations

import math

import numpy as np

MAX_PASSES = 10
# Tips job, phase 2 (OD-33): the three run lengths are stored in seconds in app/config/climb_window.json and turned into
# frames with each clip's own frame rate, so a 10 fps clip waits as long as a 30 fps clip. The other cut-offs are not times.
SECONDS_KEYS = {"n_stay": "n_stay_s", "n_hold": "n_hold_s", "n_ref": "n_ref_s"}


def to_frames(seconds: float, fps: float) -> int:
    """Seconds to a whole number of frames at this clip's frame rate: nearest frame, half up, at least 1."""
    return max(1, int(math.floor(float(seconds) * float(fps) + 0.5)))


def frame_cutoffs(cut: dict, fps: float) -> dict:
    """The config with n_stay, n_hold and n_ref in frames for this clip, from their seconds (n_stay_s, n_hold_s, n_ref_s).
    A config written before the change (frame counts only) is read as it is."""
    out = dict(cut)
    for k, ks in SECONDS_KEYS.items():
        if cut.get(ks) is not None:
            out[k] = to_frames(cut[ks], fps)
    return out


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.r_[0, mask.astype(int), 0])
    s, e = np.where(d == 1)[0], np.where(d == -1)[0]
    return list(zip(s.tolist(), (e - 1).tolist()))


def _first_stay(mask: np.ndarray, n: int) -> int | None:
    for s, e in _runs(mask):
        if e - s + 1 >= n:
            return s
    return None


def signals(fr: dict, height: float, edge_frac: float) -> dict:
    """The per-frame signals the rule reads, from rechain.read_frames(frames.csv)."""
    P = fr["pos"]
    la, ra = P["left_ankle"][:, 1], P["right_ankle"][:, 1]
    bottom = fr["box"][:, 3]                                  # box_y2: bottom of the person box, upright pixels
    with np.errstate(invalid="ignore"):
        box_ok = np.isfinite(bottom) & (bottom < height * edge_frac)
    in_frame = np.isfinite(la) & np.isfinite(ra) & box_ok
    lowest = np.fmax(la, ra)                                 # the lower foot has the larger y
    hip_y = (P["left_hip"][:, 1] + P["right_hip"][:, 1]) / 2
    lw, rw = P["left_wrist"], P["right_wrist"]
    wrist_sep_px = np.hypot(lw[:, 0] - rw[:, 0], lw[:, 1] - rw[:, 1])
    wrist_y = (lw[:, 1] + rw[:, 1]) / 2
    return {"in_frame": in_frame, "lowest": lowest, "hip_y": hip_y, "wrist_sep_px": wrist_sep_px, "wrist_y": wrist_y}


def off_mask(sig: dict, floor: float, torso: float, h_off: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return sig["in_frame"] & ((floor - sig["lowest"]) / torso > h_off)


def find_start(sig: dict, torso: float, cut: dict) -> dict:
    idx = np.where(sig["in_frame"])[0]
    n_ref, n_stay, h_off = int(cut["n_ref"]), int(cut["n_stay"]), float(cut["h_off"])
    if len(idx) < n_ref:
        return {"frame": None, "status": "no_start", "reason": "feet_never_in_frame", "floor_y": None,
                "first_feet_in_frame": int(idx[0]) if len(idx) else None, "passes": 0}
    floor = float(np.median(sig["lowest"][idx[:n_ref]]))
    start, passes = None, 0
    for passes in range(1, MAX_PASSES + 1):
        s = _first_stay(off_mask(sig, floor, torso, h_off), n_stay)
        if s is None:
            if start is None:
                return {"frame": None, "status": "no_start", "reason": "never_off_the_floor", "floor_y": floor,
                        "first_feet_in_frame": int(idx[0]), "passes": passes}
            break
        pre = idx[idx < s][-n_ref:]
        if len(pre) < 5 or (start is not None and s == start):
            start = s
            break
        nf = float(np.median(sig["lowest"][pre]))
        if abs(nf - floor) < 1e-6:
            start = s
            break
        floor, start = nf, s
    return {"frame": int(start), "status": "rule", "reason": None, "floor_y": floor, "first_feet_in_frame": int(idx[0]),
            "passes": passes}


def end_a(sig: dict, start: int) -> int | None:
    y = sig["hip_y"].copy()
    y[:start] = np.nan
    return int(np.nanargmin(y)) if np.isfinite(y).any() else None


def end_b(sig: dict, start: int, torso: float, cut: dict) -> dict:
    sep = sig["wrist_sep_px"] / torso
    my = sig["wrist_y"]
    after = np.arange(len(sep)) >= start
    known = np.isfinite(sep) & np.isfinite(my) & after
    if not known.any():
        return {"frame": None, "level_y": None}
    level = float(np.quantile(my[known], float(cut["q_top"])))         # top share of wrist heights after START
    m = known & (sep <= float(cut["d_pair"])) & (my <= level)
    for s, e in _runs(m):
        if e - s + 1 >= int(cut["n_hold"]):
            return {"frame": int(s), "level_y": level}
    return {"frame": None, "level_y": level}


def window(fr: dict, height: float, torso: float | None, cut: dict) -> dict:
    """START and the three END candidates (frame numbers), with the reason when there is no START."""
    n = fr["n"]
    out = {"n_frames": n, "start": None, "ends": {"A": None, "B": None, "C": n - 1}, "status": "no_start", "reason": None}
    if not torso:
        out["reason"] = "no_torso"
        return out
    sig = signals(fr, height, float(cut["edge_frac"]))
    st = find_start(sig, torso, cut)
    out["start_detail"] = st
    if st["frame"] is None:
        out["reason"] = st["reason"]
        return out
    s = st["frame"]
    b = end_b(sig, s, torso, cut)
    out.update(start=s, status="ok", ends={"A": end_a(sig, s), "B": b["frame"], "C": n - 1})
    out["feet_out_of_frame_at_start"] = st["first_feet_in_frame"] > 0
    return out


REASON_TEXT = {
    "feet_never_in_frame": "No start was found: both feet were not in the picture long enough to find the floor. The measures use the whole clip.",
    "never_off_the_floor": "No start was found: the feet never stayed off the floor long enough. The measures use the whole clip.",
    "no_torso": "No start was found: the app could not measure a torso length in this clip. The measures use the whole clip.",
}
