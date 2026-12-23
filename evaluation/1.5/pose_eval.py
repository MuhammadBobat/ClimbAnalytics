"""
E1 stage B evaluation (exploratory, post hoc, not pre-registered): metrics of pose runs from pose_run.py.
  e1-detectors/bin/python pose_eval.py <pose run name> [...]   ->  appends rows to stageB.csv
Tracked box of a frame = the box the pose model was run on, if at least 6 joints reached conf 0.3 (else no box).
Same pass mark as stage A (gaps, switch flags, seated cluster; clusters_<take>.csv from stage A), then trunk
presence (both hips and both shoulders >= 0.3 -- confidence scales differ between models, so the line is not
comparable across them) and jitter (step of each trunk joint between consecutive present frames / torso length of
that frame). No accuracy against ground truth (D-010).
"""
import csv
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e1lib as L  # noqa: E402
from e1lib import Box  # noqa: E402

TRUNK = [5, 6, 11, 12]


def load_clusters(take):
    p = HERE / f"clusters_{take}.csv"
    return [dict(cx=float(r["cx"]), cy=float(r["cy"]), h=float(r["median_h"])) for r in csv.DictReader(open(p))]


def read_pose(path, n):
    kp = np.full((n, 17, 3), np.nan)
    box = [None] * n
    for r in csv.DictReader(open(path)):
        i = int(r["frame"])
        if r["bx"] == "":
            continue
        box[i] = Box(float(r["bx"]), float(r["by"]), float(r["bw"]), float(r["bh"]), 1.0)
        if r["x0"] != "":
            for k in range(17):
                kp[i, k] = [float(r[f"x{k}"]), float(r[f"y{k}"]), float(r[f"c{k}"])]
    return kp, box


def main():
    rows = []
    for name in sys.argv[1:]:
        per = {}
        for take in L.WINDOWS:
            n = L.N_FRAMES[take]
            kp, box = read_pose(L.EXP / "pose" / name / f"{take}.csv", n)
            good = [(not np.isnan(kp[i, 0, 0])) and (kp[i, :, 2] >= 0.3).sum() >= 6 for i in range(n)]
            track = [box[i] if good[i] else None for i in range(n)]
            m = L.metrics(track, take, load_clusters(take))
            lo, hi = L.WINDOWS[take]
            hi = min(hi, n - 1)
            pres = [i for i in range(lo, hi + 1) if not np.isnan(kp[i, 0, 0]) and (kp[i, TRUNK, 2] >= 0.3).all()]
            steps = []
            for i in pres:
                if i + 1 in set(pres):
                    sh = (kp[i, 5, :2] + kp[i, 6, :2]) / 2
                    hp = (kp[i, 11, :2] + kp[i, 12, :2]) / 2
                    tl = float(np.hypot(*(sh - hp)))
                    if tl > 1:
                        steps += (np.hypot(*(kp[i + 1, TRUNK, :2] - kp[i, TRUNK, :2]).T) / tl).tolist()
            ms = [float(r["ms"]) for r in csv.DictReader(open(L.EXP / "pose" / name / f"{take}.ms.csv")) if float(r["ms"]) > 0]
            per[take] = dict(m, trunk_presence=len(pres) / (hi - lo + 1),
                             jitter_median=float(np.median(steps)) if steps else float("nan"),
                             jitter_p95=float(np.percentile(steps, 95)) if steps else float("nan"),
                             pose_ms=statistics.median(ms) if ms else float("nan"))
        for take, v in per.items():
            rows.append(dict(run=name, take=take, **{k: (f"{x:.4f}" if isinstance(x, float) else x) for k, x in v.items()}))
    p = HERE / "stageB.csv"
    new = not p.exists()
    with open(p, "a", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        if new:
            w.writeheader()
        w.writerows(rows)
    print("wrote", len(rows), "rows")


if __name__ == "__main__":
    main()
