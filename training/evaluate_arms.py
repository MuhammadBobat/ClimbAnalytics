"""
Evaluate each arm's best.pt once on the author's test photos (step 0.5.4a,
DECISIONS.md D-017b, D-031): per-class precision, recall, mAP50 and mAP50-95 for
box and mask, with the number of test instances. Chooses nothing and copies no
checkpoint. One output file per arm; an arm whose file exists is not run again,
so the test set is used once per arm. An arm that did not finish training (no
DONE marker) is skipped and reported.

Usage:
    python3 training/evaluate_arms.py --data <combined>/data_a.yaml \
        --runs <dir with a/ b/ c2/> --imgsz <training imgsz> --out <dir>
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

ARMS = {"A": "a", "B": "b", "C": "c2", "BV": "bv", "B2": "b2", "B3": "b3"}  # arm C is the fine-tuned second stage; BV = D-040
DEFAULT_ARMS = ["A", "B", "C"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--imgsz", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arms", nargs="+", default=DEFAULT_ARMS, choices=list(ARMS),
                    help="arms to test (default A B C; arms BV (D-040) and B2 (D-042) are named explicitly)")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for arm in args.arms:
        run = ARMS[arm]
        out = args.out / f"test_{arm}.csv"
        path = args.runs / run / "weights" / "best.pt"
        if out.exists():
            print(f"arm {arm}: {out} exists, test set already used; skipped")
            continue
        if not (args.runs / run / "DONE").exists() or not path.exists():
            print(f"arm {arm}: training did not finish; skipped")
            continue
        evaluate(arm, path, out, args)


def evaluate(arm, path, out, args):
    from ultralytics import YOLO

    rows = []
    m = YOLO(str(path)).val(data=str(args.data.resolve()), split="test", imgsz=args.imgsz, batch=1,
                            device=args.device, plots=False, project=str((args.runs / "test").resolve()),
                            name=arm, exist_ok=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    position = {c: i for i, c in enumerate(m.box.ap_class_index)}
    for c, name in m.names.items():
        for kind, metric in (("box", m.box), ("mask", m.seg)):
            i = position.get(c)
            values = ["", "", "", ""] if i is None else [
                f"{v:.4f}" for v in (metric.p[i], metric.r[i], metric.ap50[i], metric.ap[i])]
            rows.append([arm, name, kind, int(m.nt_per_class[c]), *values, digest])

    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "class", "type", "test_instances", "precision", "recall", "mAP50", "mAP50-95",
                    "checkpoint_sha256"])
        w.writerows(rows)
    print(out.read_text())


if __name__ == "__main__":
    main()
