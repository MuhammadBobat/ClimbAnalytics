"""Ego-Exo4D smoke test (D-037, EXPLORATORY, not a headline result): gap filling, working CoM, counts and an overlay
for two cam03 videos whose pose and lock stages were run by validation/validate_vitpose.py (gated lock, D-027).

Usage: ~/venvs/climbanalytics-np232/bin/python -I smoke_step.py     (inputs and outputs under ~/lab22-data/smoke/)

Stages here, settings unchanged: occlusion_handling.fill_gaps with default OcclusionParams (D-030), then
metrics.compute_com_working (D-026 addendum). The four-state classifier is NOT run (thresholds unset, D-035).
Nothing is tuned and no analysis window is assumed (the climber starts on the floor; the window rule is open, D-037).
The sex of the climbers is unknown: the male table (D-005's primary) is the default and the female table is the D-005
sensitivity check; the difference is reported.

Writes OUTSIDE the repo (mode 700 folder): per-frame tables and overlay videos. Writes INSIDE the repo only
evaluation/4.2/egoexo/smoke_summary.csv (counts; no take names or ids). Prints counts and category values only.
"""
import csv, hashlib, json, os, statistics, subprocess, sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
import cv2, numpy as np, scipy, torch, transformers, ultralytics  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402

SMOKE = Path.home() / "lab22-data" / "smoke"
SMOKE_RESOLVED = SMOKE.resolve()
assert not str(SMOKE_RESOLVED).startswith(str(REPO.resolve())), "smoke folder must be outside the repo"
VIDEOS = [("minnesota", "Minnesota_VE_Casual"), ("uniandes", "LosAndes_V#_R#")]   # (university, family) as in counts_step2.py
BODY = oh.BODY_JOINTS
BONES = [("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("left_shoulder", "left_hip"), ("right_shoulder", "right_hip"),
         ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"),
         ("left_hip", "left_knee"), ("left_knee", "left_ankle"), ("right_hip", "right_knee"), ("right_knee", "right_ankle")]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(*a):
    try:
        return subprocess.check_output(["git", "-C", str(REPO), *a], text=True).strip()
    except Exception:
        return "not recorded"


def runs(flags):
    """Lengths of runs of True."""
    out, n = [], 0
    for f in flags:
        if f:
            n += 1
        elif n:
            out.append(n); n = 0
    if n:
        out.append(n)
    return out


def torso_px(joints, t):
    try:
        sh = [joints[j].positions[t] for j in ("left_shoulder", "right_shoulder")]
        hp = [joints[j].positions[t] for j in ("left_hip", "right_hip")]
        if None in sh or None in hp:
            return None
        s = (np.mean([p[0] for p in sh]), np.mean([p[1] for p in sh])); h = (np.mean([p[0] for p in hp]), np.mean([p[1] for p in hp]))
        return float(np.hypot(s[0] - h[0], s[1] - h[1]))
    except Exception:
        return None


rows = []   # (video, university, family, measure, value)
shas = {}
for uni, fam in VIDEOS:
    vid = f"{uni}"
    vpath = SMOKE / f"in_{uni}" / "cam03.mp4"
    out = SMOKE / f"out_{uni}"
    shas[f"{uni} cam03 video"] = sha(vpath.resolve())
    shas[f"{uni} keypoints csv"] = sha(out / "cam03_keypoints.csv")
    cap = cv2.VideoCapture(str(vpath)); fps = cap.get(cv2.CAP_PROP_FPS); W = int(cap.get(3)); H = int(cap.get(4)); nvid = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    R = lambda m, v: rows.append((vid, uni, fam, m, v))
    R("video_frames", nvid); R("fps", round(fps, 3)); R("duration_s", round(nvid / fps, 2)); R("resolution", f"{W}x{H}")

    joints = metrics.load_keypoints_csv(out / "cam03_keypoints.csv")
    n = len(next(iter(joints.values())).positions)
    kp = list(csv.DictReader(open(out / "cam03_keypoints.csv", newline="")))
    det_frames = {int(r["frame_idx"]) for r in kp}
    nbox = {}
    for r in kp:
        nbox[int(r["frame_idx"])] = int(r["n_person_boxes"])
    R("frames_in_series_to_last_detection", n); R("frames_with_a_detection", len(det_frames)); R("frames_with_no_detection_before_last", n - len(det_frames))
    R("frames_after_last_detection", nvid - n)
    # raw visibility (confidence >= 0.5 and a detection)
    TRUNK = oh.TRUNK
    trunk_obs = [all(joints[j].positions[t] is not None for j in TRUNK) for t in range(n)]
    pelvis_obs = [all(joints[j].positions[t] is not None for j in ("left_hip", "right_hip")) for t in range(n)]
    R("frames_all_four_trunk_joints_observed", sum(trunk_obs)); R("frames_both_hips_observed", sum(pelvis_obs))
    # gap filling
    filled = oh.fill_gaps(joints, oh.OcclusionParams())
    cnt = Counter(fl.value for fj in filled.values() for fl in fj.flags)
    tot = sum(cnt.values())
    for k in ("observed", "tier1", "tier2", "tier3", "unavailable"):
        R(f"body_joint_frames_{k}", cnt[k]); R(f"body_joint_frames_{k}_share", round(cnt[k] / tot, 4))
    ev = Counter((e.tier.value, e.filled) for fj in filled.values() for e in fj.events)
    R("gap_events_tier2_filled", ev[("tier2", True)]); R("gap_events_tier2_not_filled", ev[("tier2", False)])
    R("gap_events_tier3", ev[("tier3", True)] + ev[("tier3", False)])
    jf = oh.as_joint_series(filled, raw_joints=joints)
    trunk_after = [all(jf[j].positions[t] is not None for j in TRUNK) for t in range(n)]
    R("frames_all_four_trunk_joints_with_position_after_filling", sum(trunk_after))
    # working CoM
    com = {s: metrics.compute_com_working(jf, s) for s in ("male", "female")}
    cm = com["male"].positions; cf = com["female"].positions
    R("frames_com_defined_male", sum(p is not None for p in cm)); R("frames_com_defined_female", sum(p is not None for p in cf))
    both = [t for t in range(n) if cm[t] is not None and cf[t] is not None]
    d = [float(np.hypot(cm[t][0] - cf[t][0], cm[t][1] - cf[t][1])) for t in both]
    tl = [x for x in (torso_px(joints, t) for t in range(n)) if x]
    if d and tl:
        med = statistics.median(tl)
        R("com_male_vs_female_mean_diff_px", round(statistics.mean(d), 2)); R("com_male_vs_female_max_diff_px", round(max(d), 2))
        R("com_male_vs_female_mean_diff_torso_lengths", round(statistics.mean(d) / med, 3)); R("median_torso_length_px_observed_frames", round(med, 1))
    # lock
    lf = list(csv.DictReader(open(out / "cam03_lock_frames.csv", newline="")))
    lk = list(csv.DictReader(open(out / "cam03_lock.csv", newline="")))
    R("lock_frames_logged", len(lf))
    for k, v in sorted(Counter(r["tier"] for r in lf).items()):
        R(f"lock_tier_{k}_frames", v)
    for k, v in sorted(Counter(r["reason"] for r in lf).items()):
        R(f"lock_reason_{k}_frames", v)
    lost = runs([r["reason"] != "accepted" for r in lf])
    R("lock_lost_events (runs of frames with no accepted box)", len(lost)); R("lock_lost_frames_total", sum(lost)); R("lock_lost_longest_run", max(lost) if lost else 0)
    # where the longest lost run starts, and how far the rejected boxes were from the gate (descriptive)
    best, cur, start = (0, None), 0, None
    for i, r in enumerate(lf):
        if r["reason"] != "accepted":
            if cur == 0: start = int(r["frame_idx"])
            cur += 1
            if cur > best[0]: best = (cur, start)
        else:
            cur = 0
    R("lock_longest_lost_run_first_frame", best[1] if best[1] is not None else "none")
    acc = [int(r["frame_idx"]) for r in lf if r["reason"] == "accepted"]
    R("lock_last_accepted_frame", max(acc) if acc else "none")
    dr = [float(r["dist_over_h_ref"]) for r in lk if r["dist_over_h_ref"]]
    if dr:
        R("lock_rejected_box_distance_over_h_ref_min", round(min(dr), 2)); R("lock_rejected_box_distance_over_h_ref_median", round(statistics.median(dr), 2))
        R("lock_gate_allowance_over_h_ref", sorted({r["allowance_over_h_ref"] for r in lk if r["allowance_over_h_ref"]})[:1])
    R("lock_rejections_logged (gate or size check rejected the legacy choice)", len(lk))
    for k, v in sorted(Counter(r["check_failed"] for r in lk).items()):
        R(f"lock_rejection_check_{k}", v)
    for k, v in sorted(Counter(r["rule_outcome"] for r in lk).items()):
        R(f"lock_rejection_outcome_{k}", v)
    R("frames_with_more_than_one_person_box_at_or_above_conf_0.5", sum(1 for r in lf if int(r["n_boxes_main"]) > 1))
    R("frames_with_at_least_one_rescue_box (conf 0.1 to 0.5)", sum(1 for r in lf if int(r["n_boxes_rescue"]) > 0))
    R("frames_where_the_chosen_box_is_a_rescue_box", sum(1 for r in lf if r["tier"] == "rescue"))
    # per-frame table (outside the repo)
    lfb = {int(r["frame_idx"]): r for r in lf}
    with open(SMOKE / f"per_frame_{uni}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t_s", "lock_tier", "lock_reason", "n_boxes_main", "n_boxes_rescue", "trunk_observed", "pelvis_observed"]
                   + [f"flag_{j}" for j in BODY] + ["com_male_x", "com_male_y", "com_female_x", "com_female_y"])
        for t in range(n):
            r = lfb.get(t, {})
            w.writerow([t, round(joints["left_hip"].timestamps[t], 3), r.get("tier", ""), r.get("reason", ""), r.get("n_boxes_main", ""), r.get("n_boxes_rescue", ""),
                        int(trunk_obs[t]), int(pelvis_obs[t])] + [filled[j].flags[t].value for j in BODY]
                       + [*(("%.2f" % v for v in cm[t]) if cm[t] else ("", "")), *(("%.2f" % v for v in cf[t]) if cf[t] else ("", ""))])
    # overlay (skeleton coloured by flag, working CoM male); frames are drawn, never displayed
    cap = cv2.VideoCapture(str(vpath))
    wr = cv2.VideoWriter(str(SMOKE / f"overlay_{uni}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for t in range(nvid):
        ok, fr = cap.read()
        if not ok:
            break
        if t < n:
            col = {j: (0, 200, 0) if filled[j].flags[t] == oh.Flag.OBSERVED else (0, 165, 255) for j in BODY if jf[j].positions[t] is not None}
            for a, b in BONES:
                if a in col and b in col:
                    pa, pb = jf[a].positions[t], jf[b].positions[t]
                    cv2.line(fr, (int(pa[0]), int(pa[1])), (int(pb[0]), int(pb[1])), (255, 255, 255), 1, cv2.LINE_AA)
            for j, c in col.items():
                p = jf[j].positions[t]; cv2.circle(fr, (int(p[0]), int(p[1])), 3, c, -1, cv2.LINE_AA)
            if cm[t] is not None:
                cv2.circle(fr, (int(cm[t][0]), int(cm[t][1])), 6, (0, 0, 255), -1, cv2.LINE_AA)
            tier = lfb.get(t, {}).get("tier", "?")
            cv2.putText(fr, f"frame {t}  lock:{tier}  green=observed orange=Kalman red=CoM(male)", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        wr.write(fr)
    wr.release(); cap.release()
    R("overlay_frames_written", nvid)
    os.chmod(SMOKE / f"overlay_{uni}.mp4", 0o600); os.chmod(SMOKE / f"per_frame_{uni}.csv", 0o600)

# ---- summary into the repo (counts only)
dest = Path(__file__).resolve().parent / "smoke_summary.csv"
info = (SMOKE / "out_uniandes" / "run_info.txt").read_text().strip().split("\n")
H = ["# script: evaluation/4.2/egoexo/smoke_step.py (EXPLORATORY smoke test, not a headline result; D-037)",
     f"# git commit: {git('rev-parse', '--short', 'HEAD')} (scripts not yet committed at run time)", f"# date: {date.today().isoformat()}",
     "# release: v2; videos: cam03 of two takes, 448-px downscaled set", "# device for pose: mps (laptop)",
     f"# versions: numpy {np.__version__}, torch {torch.__version__}, transformers {transformers.__version__}, ultralytics {ultralytics.__version__}, opencv {cv2.__version__}, scipy {scipy.__version__}",
     *[f"# pose run_info: {l}" for l in info],
     *[f"# sha256 {k}: {v}" for k, v in shas.items()],
     "# not run: four-state classifier (thresholds unset); no analysis window assumed (the climber starts on the floor; rule open)",
     "# CoM: male table (D-005 primary, sex of these climbers unknown) with female as sensitivity check"]
with open(dest, "w", newline="") as f:
    for l in H:
        f.write(l + "\n")
    w = csv.writer(f)
    w.writerow(["video", "university", "family", "measure", "value"])
    w.writerows(rows)
print(f"wrote smoke_summary.csv ({len(rows)} rows)")
for uni, _ in VIDEOS:
    print(f"== {uni}")
    for r in rows:
        if r[0] == uni:
            print(f"  {r[3]} = {r[4]}")
