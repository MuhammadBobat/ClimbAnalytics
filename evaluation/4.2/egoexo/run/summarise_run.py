"""Ego-Exo4D whole-take run (D-061): COUNTS-ONLY summary of the outputs and timings, for the trial gate and the full run.

Usage: python summarise_run.py --pose-root <pose root> --takes-meta <takes_meta.csv> [--names <take-name list>]
Prints, per group and in total: takes in the list, done, not done; frames; share of frames with a detection; share of frames where the
gated lock accepted a box; takes with no detection at all; takes whose lock lost the climber for more than 50 per cent of their frames
(a count, not a verdict); the run_info preset and detector-hash check; timing (frames per second of the pipeline, model-load overhead per
mini-batch). No take, climber or capture identifier is printed.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

LEVELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]
PRESET, YOLO = "yolov8l-pose-gate0.5", "4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"


def timing(pose_root: Path) -> dict:
    frames = proc = wall = 0.0
    n_batches = 0
    for f in glob.glob(str(pose_root / "_timing" / "*.csv")):
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                frames += float(r["total_frames"]); proc += float(r["processing_seconds"])
                wall += float(r["batch_wall_seconds"]) / int(r["batch_size"]); n_batches += 1 / int(r["batch_size"])
    return {"frames": frames, "processing_s": proc, "wall_s": wall, "minibatches": round(n_batches)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose-root", required=True)
    ap.add_argument("--takes-meta", required=True)
    ap.add_argument("--names", default=None)
    ap.add_argument("--pooled", action="store_true", help="no per-group lines (the trial: no group measure may be computed on trial takes)")
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser()
    names = {x for x in open(a.names).read().split()} if a.names else None
    with open(a.takes_meta, newline="") as fh:
        meta = [m for m in csv.DictReader(fh) if names is None or m["take_name"] in names]
    c, shares, lost = defaultdict(Counter), defaultdict(list), defaultdict(int)
    bad_runinfo = 0
    for m in meta:
        g, d = m["group"], root / m["take_name"]
        c[g]["in_list"] += 1
        if not (d / "DONE").exists():
            c[g]["not_done"] += 1
            continue
        c[g]["done"] += 1
        mj = json.load(open(d / "meta.json"))
        pp = mj.get("postprocess") or {}
        if mj.get("preset") != PRESET or mj.get("yolo_weights_sha256") != YOLO:
            bad_runinfo += 1
        nf = int(pp.get("n_video_frames", 0))
        c[g]["frames"] += nf
        c[g]["frames_with_detection"] += int(pp.get("frames_with_a_detection", 0))
        if pp.get("status") != "ok":
            c[g]["no_detection_at_all"] += 1
            continue
        acc = sum(1 for r in csv.DictReader(open(d / "lock_frames.csv", newline="")) if r["reason"] == "accepted")
        c[g]["frames_lock_accepted"] += acc
        if nf and acc / nf < 0.5:
            c[g]["takes_lock_accepted_under_half_of_frames"] += 1
    tot = Counter()
    for g in LEVELS:
        if not c[g]:
            continue
        x = c[g]
        tot.update(x)
        if a.pooled:
            continue
        print(f"{g}: takes {x['in_list']}, done {x['done']}, not done {x['not_done']}, frames {x['frames']}, "
              f"detection share {x['frames_with_detection'] / x['frames']:.3f}, lock-accepted share {x['frames_lock_accepted'] / x['frames']:.3f}, "
              f"no detection at all {x['no_detection_at_all']}, lock accepted under half of the frames in {x['takes_lock_accepted_under_half_of_frames']} takes"
              if x["frames"] else f"{g}: takes {x['in_list']}, done {x['done']}, not done {x['not_done']}")
    print(f"TOTAL: takes {tot['in_list']}, done {tot['done']}, not done {tot['not_done']}, frames {tot['frames']}")
    print(f"run_info check (preset and detector hash in every done take's meta.json): {'FAIL for ' + str(bad_runinfo) + ' takes' if bad_runinfo else 'ok'}")
    t = timing(root)
    if t["processing_s"]:
        print(f"timing: {t['frames']:.0f} frames in {t['processing_s']:.0f} s of pipeline time = {t['frames'] / t['processing_s']:.2f} frames/s; "
              f"wall incl. model loads {t['wall_s']:.0f} s over {t['minibatches']} mini-batches = {t['frames'] / t['wall_s']:.2f} frames/s; "
              f"overhead per mini-batch {(t['wall_s'] - t['processing_s']) / max(t['minibatches'], 1):.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
