"""Ego-Exo4D smoke test, lock diagnostics (D-037, EXPLORATORY; counts only, no rule changed, no frames viewed).

Usage: ~/venvs/climbanalytics-np232/bin/python -I lock_diag.py

Input (outside the repo, ~/lab22-data/smoke/): the detector's boxes at confidence >= 0.05 for the two cam03 videos
(evaluation/lock_rule/cache_boxes.py, as the box cache did) and the lock logs of the smoke run.
The unchanged gated lock (person_lock.select_climber_box, GATED_LOCK_PARAMS of validate_vitpose.py, D-027) is replayed
on the cached boxes; the replay must reproduce the smoke run's per-frame reason, else the script stops.
Output (repo): lock_diag_summary.csv and lock_diag_windows.csv (counts and medians; no ids or names).

Definitions (fixed here, not tuned):
- "no accepted box": the frame's lock reason is not "accepted".
- best box = the highest-confidence box of the frame. Height = box height in pixels of the 796 x 448 video.
- gated frame = reason "gated" (a box at conf >= 0.1 existed and all failed the gate and/or size check).
- candidate on a gated frame = the box nearest the last accepted centre among boxes at conf >= 0.5 if any (the box the
  legacy rule would choose, as in the lock log), else among boxes at conf 0.1 to 0.5 (rescue tier only).
- distance and height ratio are in units of h_ref = median height of the last size_k accepted boxes (D-027).
"""
import csv, math, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from person_lock import Box, LockParams, LockState, select_climber_box, _reference_height  # noqa: E402

SMOKE = Path.home() / "lab22-data" / "smoke"
assert not str(SMOKE.resolve()).startswith(str(REPO.resolve()))
HERE = Path(__file__).resolve().parent
P = LockParams(conf_main=0.5, gate_g0=0.25, gate_v=0.0, size_s=1.75, size_k=10, conf_rescue=0.1, release_n=None)
W = 50


def med(x):
    return round(statistics.median(x), 2) if x else ""


def rng(x):
    return f"{round(min(x), 2)} to {round(max(x), 2)}" if x else ""


def load(uni):
    boxes = defaultdict(list)
    for r in csv.DictReader(open(SMOKE / f"box_cache_{uni}" / "cam03_boxes.csv", newline="")):
        if r["box_idx"] != "-1":
            boxes[int(r["frame_idx"])].append(Box(float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"]), float(r["conf"])))
    lf = {int(r["frame_idx"]): r for r in csv.DictReader(open(SMOKE / f"out_{uni}" / "cam03_lock_frames.csv", newline=""))}
    return boxes, lf


def replay(boxes, lf):
    """Per frame: (chosen box or None, info, state before, h_ref before)."""
    st, out = LockState(), []
    for t in range(len(lf)):
        before = st
        chosen, st, info = select_climber_box(boxes.get(t, []), st, P)
        assert info.reason == lf[t]["reason"] and info.tier == lf[t]["tier"], "replay does not reproduce the smoke run"
        href = _reference_height(before, P.size_k) if before.center is not None else None
        out.append((chosen, info, before, href))
    return out


rows, win = [], []
def S(video, measure, value):
    rows.append((video, measure, value))

# ---------------- Minnesota
boxes, lf = load("minnesota")
rp = replay(boxes, lf)
n = len(lf)
S("minnesota", "frames", n)
no_acc = [t for t in range(n) if rp[t][0] is None]
acc = [t for t in range(n) if rp[t][0] is not None]
S("minnesota", "replay_reproduces_smoke_run_all_frames", "yes")
S("minnesota", "frames_no_accepted_box", len(no_acc))
for c in (0.05, 0.1, 0.5):
    S("minnesota", f"no_accepted_box_frames_with_any_box_conf_ge_{c}", sum(1 for t in no_acc if any(b.conf >= c for b in boxes.get(t, []))))
S("minnesota", "no_accepted_box_frames_with_no_box_at_all_ge_0.05", sum(1 for t in no_acc if not boxes.get(t)))
best = lambda t: max(boxes[t], key=lambda b: b.conf)
hn = [best(t).h for t in no_acc if boxes.get(t)]
S("minnesota", "no_accepted_best_box_height_px_median", med(hn)); S("minnesota", "no_accepted_best_box_height_px_range", rng(hn))
S("minnesota", "no_accepted_best_box_height_px_n", len(hn))
cn = [best(t).conf for t in no_acc if boxes.get(t)]
S("minnesota", "no_accepted_best_box_conf_median", med(cn)); S("minnesota", "no_accepted_best_box_conf_range", rng(cn))
ha = [rp[t][0].h for t in acc]
S("minnesota", "accepted_box_height_px_median", med(ha)); S("minnesota", "accepted_box_height_px_range", rng(ha)); S("minnesota", "accepted_box_height_px_n", len(ha))
ca = [rp[t][0].conf for t in acc]
S("minnesota", "accepted_box_conf_median", med(ca)); S("minnesota", "accepted_box_conf_range", rng(ca))
S("minnesota", "accepted_frames_by_tier", "; ".join(f"{k}={v}" for k, v in sorted(Counter(rp[t][1].tier for t in acc).items())))
for w0 in range(0, n, W):
    ts = range(w0, min(w0 + W, n)); na = [t for t in ts if rp[t][0] is None]
    hh = [best(t).h for t in na if boxes.get(t)]
    win.append(("minnesota", w0, ts[-1], len(ts), len(na),
                sum(1 for t in na if any(b.conf >= 0.05 for b in boxes.get(t, []))),
                sum(1 for t in na if any(b.conf >= 0.1 for b in boxes.get(t, []))),
                sum(1 for t in na if any(b.conf >= 0.5 for b in boxes.get(t, []))),
                med(hh), med([rp[t][0].h for t in ts if rp[t][0] is not None]), "", "", "", ""))

# ---------------- Uniandes
boxes, lf = load("uniandes")
rp = replay(boxes, lf)
n = len(lf)
S("uniandes", "frames", n); S("uniandes", "replay_reproduces_smoke_run_all_frames", "yes")
gated = [t for t in range(n) if rp[t][1].reason == "gated"]
S("uniandes", "frames_gated", len(gated))
S("uniandes", "frames_no_box_reason", sum(1 for t in range(n) if rp[t][1].reason == "no_box"))
S("uniandes", "frames_accepted", sum(1 for t in range(n) if rp[t][0] is not None))
S("uniandes", "gated_frames_with_any_box_conf_ge_0.5", sum(1 for t in gated if any(b.conf >= 0.5 for b in boxes[t])))
S("uniandes", "gated_frames_with_boxes_only_in_conf_0.1_to_0.5", sum(1 for t in gated if not any(b.conf >= 0.5 for b in boxes[t])))
S("uniandes", "gated_frames_with_any_box_conf_ge_0.05_boxes_mean", round(statistics.mean(len(boxes[t]) for t in gated), 2))


def judge(t):
    """(candidate, tier_of_candidate, dist/h_ref, ratio, gate_failed, size_failed); state is the frozen lock state before t."""
    _, _, before, href = rp[t]
    main = [b for b in boxes[t] if b.conf >= 0.5]; res = [b for b in boxes[t] if 0.1 <= b.conf < 0.5]
    pool, tier = (main, "main") if main else (res, "rescue")
    c = min(pool, key=lambda b: (b.center[0] - before.center[0]) ** 2 + (b.center[1] - before.center[1]) ** 2)
    d = math.hypot(c.center[0] - before.center[0], c.center[1] - before.center[1]) / href
    r = c.h / href
    return c, tier, d, r, d > P.gate_g0 + P.gate_v * before.gap, (r > P.size_s or r < 1 / P.size_s)


J = {t: judge(t) for t in gated}
for tier in ("main", "rescue"):
    for lab, f in (("gate_only", lambda j: j[4] and not j[5]), ("size_only", lambda j: j[5] and not j[4]), ("both", lambda j: j[4] and j[5])):
        S("uniandes", f"gated_frames_{lab}_candidate_{tier}_tier", sum(1 for t in gated if J[t][1] == tier and f(J[t])))
for lab, f in (("gate_only", lambda j: j[4] and not j[5]), ("size_only", lambda j: j[5] and not j[4]), ("both", lambda j: j[4] and j[5])):
    S("uniandes", f"gated_frames_{lab}_candidate_any_tier", sum(1 for t in gated if f(J[t])))
S("uniandes", "gated_frames_where_any_box_passes_size_check", sum(1 for t in gated if any(1 / P.size_s <= b.h / rp[t][3] <= P.size_s for b in boxes[t] if b.conf >= 0.1)))
S("uniandes", "gated_frames_where_any_box_passes_gate", sum(1 for t in gated if any(math.hypot(b.center[0] - rp[t][2].center[0], b.center[1] - rp[t][2].center[1]) / rp[t][3] <= P.gate_g0 for b in boxes[t] if b.conf >= 0.1)))
last = max(t for t in range(n) if rp[t][0] is not None)
S("uniandes", "last_accepted_frame", last)
S("uniandes", "h_ref_px_at_frame_after_last_accepted (state frozen from there on)", round(rp[last + 1][3], 1) if last + 1 < n else "")
S("uniandes", "last_accepted_centre_x_y_px", f"{rp[last + 1][2].center[0]:.0f}, {rp[last + 1][2].center[1]:.0f}" if last + 1 < n else "")
hg = [J[t][0].h for t in gated]; ha = [rp[t][0].h for t in range(n) if rp[t][0] is not None]
S("uniandes", "gated_candidate_height_px_median", med(hg)); S("uniandes", "gated_candidate_height_px_range", rng(hg)); S("uniandes", "gated_candidate_height_px_n", len(hg))
S("uniandes", "accepted_box_height_px_median", med(ha)); S("uniandes", "accepted_box_height_px_range", rng(ha)); S("uniandes", "accepted_box_height_px_n", len(ha))
S("uniandes", "gated_candidate_conf_median", med([J[t][0].conf for t in gated])); S("uniandes", "accepted_box_conf_median", med([rp[t][0].conf for t in range(n) if rp[t][0] is not None]))
# boxes whose height is close to the accepted heights, wherever they are (descriptive)
lo, hi = statistics.quantiles(ha, n=20)[0], statistics.quantiles(ha, n=20)[-1]
S("uniandes", "accepted_height_5th_to_95th_percentile_px", f"{lo:.1f} to {hi:.1f}")
S("uniandes", "gated_frames_with_a_box_conf_ge_0.1_inside_that_height_range", sum(1 for t in gated if any(lo <= b.h <= hi for b in boxes[t] if b.conf >= 0.1)))
S("uniandes", "gated_frames_with_a_box_conf_ge_0.5_inside_that_height_range", sum(1 for t in gated if any(lo <= b.h <= hi for b in boxes[t] if b.conf >= 0.5)))
for w0 in range(0, n, W):
    ts = range(w0, min(w0 + W, n)); g = [t for t in ts if t in J]
    acc_t = [t for t in ts if rp[t][0] is not None]
    win.append(("uniandes", w0, ts[-1], len(ts), len(ts) - len(acc_t),
                "", "", "", "", med([rp[t][0].h for t in acc_t]),
                len(g), med([J[t][2] for t in g]), med([J[t][3] for t in g]), med([J[t][0].h for t in g])))

with open(HERE / "lock_diag_summary.csv", "w", newline="") as f:
    f.write("# script: evaluation/4.2/egoexo/lock_diag.py (EXPLORATORY diagnostics, D-037; no rule changed; counts only)\n")
    f.write("# boxes: YOLOv8n person at conf >= 0.05 via evaluation/lock_rule/cache_boxes.py on cam03 of the two smoke takes; lock replayed unchanged (D-027) and checked to reproduce the smoke run on every frame\n")
    w = csv.writer(f); w.writerow(["video", "measure", "value"]); w.writerows(rows)
with open(HERE / "lock_diag_windows.csv", "w", newline="") as f:
    f.write(f"# per {W}-frame window; Minnesota columns 6-10 describe frames with no accepted box; Uniandes columns 11-14 describe gated frames (candidate box); heights in px; distance and ratio in h_ref\n")
    w = csv.writer(f)
    w.writerow(["video", "first_frame", "last_frame", "frames", "frames_no_accepted_box", "no_acc_with_box_ge_0.05", "no_acc_with_box_ge_0.1", "no_acc_with_box_ge_0.5",
                "no_acc_best_box_height_px_median", "accepted_box_height_px_median", "gated_frames", "gated_dist_over_h_ref_median", "gated_h_ratio_to_h_ref_median", "gated_candidate_height_px_median"])
    w.writerows(win)
for v, m, x in rows:
    print(f"{v}: {m} = {x}")
print("--- windows")
for r in win:
    print(*r, sep=" | ")
