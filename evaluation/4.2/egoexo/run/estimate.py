"""Ego-Exo4D whole-take run, task 8 (D-061): ranges for data size, batches, transfer time and GPU hours, each printed WITH its basis.

Usage (after the size check and the trial):
  python3 -I estimate.py --takes-meta ~/lab22-data/run/takes_meta.csv --dry-run-json ~/lab22-data/run/dry/all721.json
        [--cam03-gib X --allcam-gib Y   (from plan_batches.py)] [--trial-fps-lo A --trial-fps-hi B  (from summarise_run.py, per mini-batch)]
        [--transfer-mb-s-lo C --transfer-mb-s-hi D  (rsync's reported rate on the trial copy)] [--overhead-s-per-minibatch E]
Nothing is invented: a line whose input was not given prints 'unknown: needs <input>'. Frame totals assume the frame rate given with
--fps (default 30, the rate of the only two cam03 videos seen; confirm from meta.json after the trial).
Formulas: frames = sum(duration) x fps; GPU hours = frames / (frames per second) / 3600 (+ model-load overhead per mini-batch of 10);
transfer time = bytes / throughput; wall-clock = GPU hours / min(array tasks, 4 GPUs).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

GIB = 1024 ** 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--takes-meta", required=True)
    ap.add_argument("--dry-run-json")
    ap.add_argument("--cam03-gib", type=float)
    ap.add_argument("--allcam-gib", type=float)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--trial-fps-lo", type=float)
    ap.add_argument("--trial-fps-hi", type=float)
    ap.add_argument("--overhead-s-per-minibatch", type=float)
    ap.add_argument("--transfer-mb-s-lo", type=float)
    ap.add_argument("--transfer-mb-s-hi", type=float)
    ap.add_argument("--tasks", type=int, default=4, help="array tasks run at once (at most 4 GPUs)")
    a = ap.parse_args(argv)
    with open(os.path.expanduser(a.takes_meta), newline="") as fh:
        durs = [float(r["duration_sec"]) for r in csv.DictReader(fh)]
    secs = sum(durs)
    frames = secs * a.fps
    print(f"takes {len(durs)}; summed duration {secs:.0f} s = {secs/3600:.2f} h; frames at {a.fps:g} fps = {frames:.0f}   [basis: takes.json duration_sec; fps assumed]")
    if a.dry_run_json:
        j = json.load(open(os.path.expanduser(a.dry_run_json)))
        gb = j["selected"]["bytes"] / GIB
        print(f"data fetched by lab22 (all exo cameras): {gb:.3f} GiB in {j['selected']['files']} files   [basis: the author's dry run]")
    else:
        print("data fetched by lab22: unknown: needs --dry-run-json (the author's dry run)")
    if a.cam03_gib:
        print(f"cam03 only (what is copied to the CSF): {a.cam03_gib:.3f} GiB   [basis: sizes in the saved manifest]")
    else:
        print("cam03 only: unknown: needs --cam03-gib (plan_batches.py reads it from the manifest)")
    if a.cam03_gib and a.transfer_mb_s_lo and a.transfer_mb_s_hi:
        b = a.cam03_gib * 1024
        print(f"transfer time: {b / a.transfer_mb_s_hi / 60:.1f} to {b / a.transfer_mb_s_lo / 60:.1f} min   [basis: {a.transfer_mb_s_lo:g} to {a.transfer_mb_s_hi:g} MB/s seen on the trial copy; MB = 1024^2 B]")
    else:
        print("transfer time: unknown: needs --cam03-gib and the throughput range from the trial copy")
    if a.trial_fps_lo and a.trial_fps_hi:
        ov = a.overhead_s_per_minibatch or 0.0
        mb = math.ceil(len(durs) / 10)
        lo = frames / a.trial_fps_hi / 3600 + mb * ov / 3600
        hi = frames / a.trial_fps_lo / 3600 + mb * ov / 3600
        print(f"GPU hours: {lo:.1f} to {hi:.1f} h   [basis: {a.trial_fps_lo:g} to {a.trial_fps_hi:g} frames/s measured in the trial (one GPU type), {mb} mini-batches x {ov:g} s load overhead]")
        print(f"wall-clock with {a.tasks} GPUs at once: {lo / a.tasks:.1f} to {hi / a.tasks:.1f} h, queue time not included (unknown)")
        print("not covered: a different GPU type (gpuA vs gpuL), takes longer than the trial's, re-runs of failed tasks (up to 2 each)")
    else:
        print("GPU hours: unknown: needs the trial's frames/s range (summarise_run.py)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
