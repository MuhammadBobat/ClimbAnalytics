"""Ego-Exo4D whole-take run, task 6 (D-061, D-058, D-059): the private manifest `validation/known_groups_eval.py` needs.

Usage: python build_manifest.py --pose-root <run output root> --takes-meta <takes_meta.csv> --out <manifest.csv> --status-out <status.csv>
       [--only-list <file of take names>]   (e.g. the trial list; default: every take that has a DONE marker)

Per take (whole-take per-frame outputs of the run): the climb window of D-058, computed with evaluation/3.6_climb_window/rule.py
unchanged (find_start_v2 for START with its labelled fallback; END = the first frame after START with the highest wrists,
rule.end_a), from the keypoints (observed, or D-030 tier 2). A manifest row is written only when START and END are both found
and END >= START. A take without a window is NOT written (a blank window would mean 'whole file' to the known-groups script);
it goes to the status file and is counted per group in the printed summary. D-059 (usable piece, 5 s) is applied later, by
known_groups_eval.py, to these windows.
Manifest columns: climber, group, keypoints_csv, first_frame, last_frame (inclusive), plus start_status, end_uncertain.
Both output files are private (outside the repo, mode 600). Prints counts only.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evaluation" / "3.6_climb_window"))
import private  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import rule  # noqa: E402

BODY12 = list(oh.BODY_JOINTS)
LEVELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]


def load_w(keypoints_csv: Path, img_h: int, fps: float) -> SimpleNamespace:
    """The object rule.py reads (pos, flag, box, torso, img_h, n), built from one take's keypoints CSV as wlib.load_full builds it."""
    joints = metrics.load_keypoints_csv(keypoints_csv)
    n = len(next(iter(joints.values())).positions)
    filled = oh.fill_gaps(joints)
    pos = {j: np.array([p if p is not None else (np.nan, np.nan) for p in filled[j].positions], float) for j in BODY12}
    flag = {j: np.array([fl.value for fl in filled[j].flags]) for j in BODY12}
    box = np.full((n, 4), np.nan)
    seen = set()
    with open(keypoints_csv, newline="") as fh:
        for r in csv.DictReader(fh):
            t = int(r["frame_idx"])
            if t not in seen:
                seen.add(t)
                box[t] = [float(r["bbox_x"]), float(r["bbox_y"]), float(r["bbox_w"]), float(r["bbox_h"])]
    obs = lambda j: np.array([p is not None for p in joints[j].positions])
    ok = obs("left_shoulder") & obs("right_shoulder") & obs("left_hip") & obs("right_hip")
    raw = lambda j: np.array([p if p is not None else (np.nan, np.nan) for p in joints[j].positions], float)
    d = np.hypot(*(((raw("left_shoulder") + raw("right_shoulder")) / 2) - ((raw("left_hip") + raw("right_hip")) / 2)).T)[ok]
    torso = float(np.median(d)) if len(d) else float("nan")
    return SimpleNamespace(n=n, fps=fps, pos=pos, flag=flag, box=box, torso=torso, img_h=img_h)


def window(w) -> dict:
    s = rule.find_start_v2(w)
    out = {"start": s["start"], "start_status": s["status"], "end": None, "end_uncertain": ""}
    if s["start"] is None or not np.isfinite(w.torso):
        return out
    _pel, wri = rule.end_a(w, s["start"])
    if wri is not None:
        out["end"] = int(wri)
        out["end_uncertain"] = int(rule.wrist_gap_near(w, wri))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose-root", required=True)
    ap.add_argument("--takes-meta", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--status-out", required=True)
    ap.add_argument("--only-list", default=None)
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser()
    only = {x.strip() for x in open(a.only_list).read().split() if x.strip()} if a.only_list else None
    with open(Path(a.takes_meta).expanduser(), newline="") as fh:
        meta = list(csv.DictReader(fh))
    rows_out, status, counts = [], [], defaultdict(Counter)
    for m in meta:
        name, g = m["take_name"], m["group"]
        if only is not None and name not in only:
            continue
        counts[g]["in_list"] += 1
        d = root / name
        if not (d / "DONE").exists():
            status.append([name, g, "not_done", "", "", "", ""]); counts[g]["not_done"] += 1
            continue
        with open(d / "meta.json") as fh:
            vm = json.load(fh)
        if (vm.get("postprocess") or {}).get("status") != "ok":
            status.append([name, g, "no_detection", "", "", "", ""]); counts[g]["no_detection"] += 1
            continue
        w = load_w(d / "keypoints.csv", int(vm["height"]), float(vm["fps"]))
        win = window(w)
        ok = win["start"] is not None and win["end"] is not None and win["end"] >= win["start"]
        st = "window" if ok else ("end_before_start" if win["start"] is not None and win["end"] is not None else "undetermined")
        status.append([name, g, st, win["start"], win["end"], win["start_status"], win["end_uncertain"]])
        counts[g][st] += 1
        if ok:
            counts[g]["start_" + win["start_status"]] += 1
            counts[g]["end_uncertain"] += int(win["end_uncertain"] or 0)
            rows_out.append([m["climber"], g, str(d / "keypoints.csv"), win["start"], win["end"], win["start_status"], win["end_uncertain"]])
    buf = io.StringIO()
    csv.writer(buf).writerows([["climber", "group", "keypoints_csv", "first_frame", "last_frame", "start_status", "end_uncertain"]] + rows_out)
    private.write_private(a.out, buf.getvalue())
    buf = io.StringIO()
    csv.writer(buf).writerows([["take_name", "group", "status", "start", "end", "start_status", "end_uncertain"]] + status)
    private.write_private(a.status_out, buf.getvalue())
    print("manifest rows:", len(rows_out), "| climbers in the manifest:", len({r[0] for r in rows_out}))
    for g in LEVELS:
        if counts[g]:
            print(f"  {g}: {dict(counts[g])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
