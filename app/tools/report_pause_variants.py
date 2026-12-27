"""Pause test, REPORT ONLY (tips follow-up, item 6). Changes nothing: no config, no stored file, no app rule.

For each clip folder given, lists the pauses (first frame, last frame, start s, end s) under:
  (a) the current rule: plateau stops (D-036, D-060) as backend/pauses.py finds them on frames.csv;
  (b) (a) cut to the draft climb window [START, END] (OD-25), for END = A and END = C; a span cut below the rule's
      minimum duration (3 s) is dropped, as the rule would drop it;
  (c) (b) plus a limb-travel rule: a span stays only if no wrist or ankle moves more than D torso lengths (Euclidean, clip
      torso of absolute_immobility.torso_length) from its position at the start of the span, for each D given.
      A joint position counts only on frames where the chain uses it (tier 0 or 2, as rechain.build_filled); the reference
      is the joint's first such position in the span. A joint with no such position in the span cannot be checked: it is
      listed as unknown and does not remove the span (a stale point is never guessed, CLAUDE.md rule 4).
Exploratory. No version and no D is chosen here. No literature source for the limb-travel rule (the author's definition:
a pause allows jitter and failed attempts; it is not a pause if a hand or foot goes to a different hold).
Usage (from the repo root): python -m app.tools.report_pause_variants out.json CLIP_DIR [CLIP_DIR ...] [--labels FILE]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from app.backend import climb_window as cw
from app.backend import clip_extras, pauses, paths, rechain

import absolute_immobility as ai  # noqa: E402

LIMBS = ["left_wrist", "right_wrist", "left_ankle", "right_ankle"]
DS = [0.15, 0.25, 0.4]


def limb_travel(fr: dict, a: int, b: int, torso: float) -> dict:
    out = {}
    for j in LIMBS:
        p = fr["pos"][j][a:b + 1]
        ok = np.isin(fr["tier"][j][a:b + 1], (0, 2)) & np.isfinite(p).all(axis=1)
        if not ok.any():
            out[j] = None
            continue
        ref = p[np.argmax(ok)]
        out[j] = round(float(np.max(np.hypot(*(p[ok] - ref).T)) / torso), 4)
    return out


def limb_net(fr: dict, a: int, b: int, torso: float) -> dict:
    """Context only, not part of rule (c): distance from the joint's first to its last usable position in the span."""
    out = {}
    for j in LIMBS:
        p = fr["pos"][j][a:b + 1]
        ok = np.where(np.isin(fr["tier"][j][a:b + 1], (0, 2)) & np.isfinite(p).all(axis=1))[0]
        out[j] = None if not len(ok) else round(float(np.hypot(*(p[ok[-1]] - p[ok[0]])) / torso), 4)
    return out


def run(clip_dir: Path, ds: list[float]) -> dict:
    clip = paths.load_json(clip_dir / "clip.json")
    fps = clip["video"]["fps"]
    fr = rechain.read_frames(clip_dir / "frames.csv")
    filled = rechain.build_filled(fr, fps)
    torso = ai.torso_length(filled).median_px
    pl = pauses.pause_list(clip_dir)
    mind = pl["min_duration_s"]
    cut = cw.frame_cutoffs(paths.load_json(clip_extras.CW_CONFIG), fps)
    w = cw.window(fr, clip["video"]["height"], torso, cut)
    t = lambda f: round(f / fps, 3)  # noqa: E731
    span = lambda n, a, b: {"n": n, "first": a, "last": b, "start_s": t(a), "end_s": round(t(a) + (b - a + 1) / fps, 3),  # noqa: E731
                            "duration_s": round((b - a + 1) / fps, 3)}
    out = {"clip": clip["original_filename"], "fps": fps, "torso_px": round(torso, 2), "window": {"start": w["start"], "ends": w["ends"]},
           "a": [{k: p[k] for k in ("n", "first", "last", "start_s", "end_s", "duration_s")} for p in pl["pauses"]], "b": {}, "c": {}}
    for end in ("A", "C"):
        s, e = w["start"], w["ends"][end]
        kept = []
        if s is not None and e is not None:
            for p in pl["pauses"]:
                a, b = max(p["first"], s), min(p["last"], e)
                if b >= a and (b - a + 1) / fps >= mind - 1e-9:
                    kept.append(span(p["n"], a, b))
        out["b"][end] = kept
        for d in ds:
            rows = []
            for p in kept:
                tr = limb_travel(fr, p["first"], p["last"], torso)
                moved = [j for j, v in tr.items() if v is not None and v > d]
                rows.append({**p, "travel_torso": tr, "net_torso_context": limb_net(fr, p["first"], p["last"], torso), "unknown_joints": [j for j, v in tr.items() if v is None],
                             "kept": not moved, "moved": moved})
            out["c"][f"{end}_D{d}"] = rows
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--labels")
    ap.add_argument("--d", type=float, nargs="*", default=DS)
    a = ap.parse_args()
    res = [run(Path(c), a.d) for c in a.clips]
    if a.labels:
        lab = {c["clip"]: c for c in json.load(open(a.labels))["clips"]}
        for r in res:
            L = lab.get(r["clip"]) or {}
            if L.get("pauses"):
                real = {p["n"]: p["real"] for p in L["pauses"]}
                r["labelled"] = {"real": real,
                                 "a": [p["n"] for p in r["a"]],
                                 **{f"b_{e}": [p["n"] for p in r["b"][e]] for e in r["b"]},
                                 **{f"c_{k}": [p["n"] for p in rows if p["kept"]] for k, rows in r["c"].items()}}
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
