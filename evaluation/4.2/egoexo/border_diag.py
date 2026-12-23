"""Ego-Exo4D smoke test, border and h_ref diagnostics on the Uniandes cam03 video (D-037, EXPLORATORY; counts only; no rule changed).

Usage: ~/venvs/climbanalytics-np232/bin/python -I border_diag.py

Replays the unchanged gated lock (D-027) on the 0.05-floor box cache. Border touch = box within 2 px of any frame edge
(796 x 448); bottom edge = box bottom within 2 px of the bottom. Groups: accepted boxes (frames up to the last accepted, 263)
and gated candidates (the box nearest the last accepted centre, boxes at 0.5 or above if any, else 0.1 to 0.5, as in lock_diag.py).
State at frame t = after processing frame t: h_ref of the last 10 accepted boxes, and the most recent accepted box.
"""
import csv, math, statistics, sys
from collections import defaultdict
from pathlib import Path
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)
REPO = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(REPO))
from person_lock import Box, LockParams, LockState, select_climber_box, _reference_height  # noqa: E402
SMOKE = Path.home() / "lab22-data" / "smoke"; W, H, TOL = 796, 448, 2
P = LockParams(conf_main=0.5, gate_g0=0.25, gate_v=0.0, size_s=1.75, size_k=10, conf_rescue=0.1, release_n=None)
boxes = defaultdict(list)
for r in csv.DictReader(open(SMOKE / "box_cache_uniandes" / "cam03_boxes.csv", newline="")):
    if r["box_idx"] != "-1":
        boxes[int(r["frame_idx"])].append(Box(float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"]), float(r["conf"])))
lf = list(csv.DictReader(open(SMOKE / "out_uniandes" / "cam03_lock_frames.csv", newline="")))
touch = lambda b: b.x <= TOL or b.y <= TOL or b.x + b.w >= W - TOL or b.y + b.h >= H - TOL
bottom = lambda b: b.y + b.h >= H - TOL
st = LockState(); acc, cand, snap, lastbox = [], [], {}, None
for t in range(len(lf)):
    before = st
    ch, st, info = select_climber_box(boxes.get(t, []), st, P)
    assert info.reason == lf[t]["reason"]
    if ch is not None:
        acc.append(ch); lastbox = (t, ch)
    elif info.reason == "gated":
        main = [b for b in boxes[t] if b.conf >= 0.5]; pool = main or [b for b in boxes[t] if 0.1 <= b.conf < 0.5]
        cand.append(min(pool, key=lambda b: (b.center[0] - before.center[0]) ** 2 + (b.center[1] - before.center[1]) ** 2))
    if t in (150, 200, 250, 263):
        snap[t] = (round(_reference_height(st, P.size_k), 1), lastbox[0], round(lastbox[1].center[0], 1), round(lastbox[1].center[1], 1), round(lastbox[1].h, 1))
rows = [("accepted_boxes", len(acc), sum(map(touch, acc)), sum(map(bottom, acc))),
        ("gated_candidates", len(cand), sum(map(touch, cand)), sum(map(bottom, cand)))]
with open(Path(__file__).resolve().parent / "border_diag.csv", "w", newline="") as f:
    f.write("# script: evaluation/4.2/egoexo/border_diag.py (EXPLORATORY, D-037; counts only; Uniandes cam03; border tolerance 2 px)\n")
    w = csv.writer(f); w.writerow(["group", "boxes", "touching_any_border", "touching_bottom_edge"]); w.writerows(rows)
    w.writerow([]); w.writerow(["frame", "h_ref_px", "last_accepted_frame", "last_accepted_centre_x", "last_accepted_centre_y", "last_accepted_height_px"])
    for t, v in snap.items(): w.writerow([t, *v])
for r in rows: print(*r)
for t, v in snap.items(): print(t, *v)
