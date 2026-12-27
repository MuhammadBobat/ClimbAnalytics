"""Start check, REPORT ONLY (tips follow-up, item 7). Changes nothing: the start rule (climb_window.find_start, OD-25,
same shape as D-058) and its config are read, not edited.

For one clip: per frame in a range, the floor estimate (each pass of find_start), each ankle's height above the final floor
in torso lengths (image y grows downward; height = (floor - ankle y) / torso), the edge test of the person box, whether the
lower ankle is above h_off (the rule's test: both feet visible and the LOWER foot above h_off, so both feet above), and the
runs of off-floor frames, so the condition that ended each early run is named. For every clip: the start under the current
rule and with h_off halved (n_stay, n_ref and edge_frac unchanged). Exploratory; no literature source.
Usage (repo root): python -m app.tools.report_start_check out.json --detail CLIP_DIR --frames 0 150 CLIP_DIR [CLIP_DIR ...]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from app.backend import climb_window as cw
from app.backend import clip_extras, paths, rechain

import absolute_immobility as ai  # noqa: E402


def load(clip_dir: Path):
    clip = paths.load_json(clip_dir / "clip.json")
    fps = clip["video"]["fps"]
    fr = rechain.read_frames(clip_dir / "frames.csv")
    torso = ai.torso_length(rechain.build_filled(fr, fps)).median_px
    cut = cw.frame_cutoffs(paths.load_json(clip_extras.CW_CONFIG), fps)
    sig = cw.signals(fr, clip["video"]["height"], float(cut["edge_frac"]))
    return clip, fps, fr, torso, cut, sig


def floors(sig, torso, cut) -> list[float]:
    """The floor of every pass of find_start, in order (the same loop, recorded)."""
    idx = np.where(sig["in_frame"])[0]
    n_ref, n_stay, h_off = int(cut["n_ref"]), int(cut["n_stay"]), float(cut["h_off"])
    if len(idx) < n_ref:
        return []
    floor = float(np.median(sig["lowest"][idx[:n_ref]]))
    out, start = [floor], None
    for _ in range(cw.MAX_PASSES):
        s = cw._first_stay(cw.off_mask(sig, floor, torso, h_off), n_stay)
        if s is None:
            break
        pre = idx[idx < s][-n_ref:]
        if len(pre) < 5 or (start is not None and s == start):
            break
        nf = float(np.median(sig["lowest"][pre]))
        if abs(nf - floor) < 1e-6:
            break
        floor, start = nf, s
        out.append(floor)
    return out


def detail(clip_dir: Path, f0: int, f1: int) -> dict:
    clip, fps, fr, torso, cut, sig = load(clip_dir)
    st = cw.find_start(sig, torso, cut)
    fl = st["floor_y"]
    P = fr["pos"]
    h = lambda y: None if not np.isfinite(y) else round(float((fl - y) / torso), 4)  # noqa: E731
    hoff = float(cut["h_off"])
    off = cw.off_mask(sig, fl, torso, hoff)
    rows = []
    for t in range(f0, min(f1, fr["n"] - 1) + 1):
        la, ra = P["left_ankle"][t, 1], P["right_ankle"][t, 1]
        lh, rh = h(la), h(ra)
        why = []
        if not np.isfinite(la): why.append("left ankle not estimated")
        if not np.isfinite(ra): why.append("right ankle not estimated")
        b = fr["box"][t, 3]
        if not (np.isfinite(b) and b < clip["video"]["height"] * float(cut["edge_frac"])): why.append("person box at the bottom edge")
        if np.isfinite(la) and np.isfinite(ra) and min(lh, rh) <= hoff: why.append("lower foot not above h_off")
        rows.append({"frame": t, "t_s": round(t / fps, 3), "left_foot": lh, "right_foot": rh,
                     "left_tier": int(fr["tier"]["left_ankle"][t]), "right_tier": int(fr["tier"]["right_ankle"][t]),
                     "both_above_h_off": bool(off[t]), "not_off_because": why})
    runs = [{"first": s, "last": e, "frames": e - s + 1, "t_s": [round(s / fps, 3), round((e + 1) / fps, 3)]}
            for s, e in cw._runs(off) if s <= f1]
    return {"clip": clip["original_filename"], "fps": fps, "torso_px": round(torso, 2), "h_off": hoff, "n_stay": int(cut["n_stay"]),
            "n_ref": int(cut["n_ref"]), "floor_passes_y": [round(x, 2) for x in floors(sig, torso, cut)], "floor_final_y": round(fl, 2),
            "start": st, "off_runs_from_frame_0": runs, "rows": rows}


def starts(clip_dir: Path) -> dict:
    clip, fps, fr, torso, cut, sig = load(clip_dir)
    out = {"clip": clip["original_filename"]}
    for name, k in (("current", 1.0), ("h_off_halved", 0.5)):
        c = dict(cut, h_off=float(cut["h_off"]) * k)
        s = cw.find_start(sig, torso, c)["frame"]
        out[name] = {"h_off": round(c["h_off"], 4), "frame": s, "t_s": None if s is None else round(s / fps, 3)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--detail")
    ap.add_argument("--frames", type=int, nargs=2, default=[0, 150])
    a = ap.parse_args()
    res = {"starts": [starts(Path(c)) for c in a.clips]}
    if a.detail:
        res["detail"] = detail(Path(a.detail), *a.frames)
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
