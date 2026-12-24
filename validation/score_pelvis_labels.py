"""
Score the classifier's pelvis moving/static labels against the author's intervals (check only; D-014 tIoU; D-004a).
For every cell of the committed grid (validation/known_groups_config.json; the script refuses unless it is committed and unmodified, and never writes it)
and the flagged primary cell. NOTHING is selected from this result: the author decides before any group result.

Pelvis moving = state in {postural_regulation, traction} after the cell's minimum-duration smoothing; static = {immobility, hold_interaction};
unknown frames are not scored (their share is reported). Only frames the author labelled are scored.
Measures per cell: frame agreement (accuracy), per-class frame IoU (moving, static), share of labelled frames the classifier calls unknown, and
interval-level tIoU (Maschek & Schedl 2025 via D-014): for each author interval, the best tIoU against the classifier's runs of the same class,
reported as the mean, the share with tIoU > 0 and the share with tIoU >= 0.5.

  python validation/score_pelvis_labels.py --keypoints CSV --labels NAME --out PATH [--first-frame N --last-frame M]
Labels are read from ~/lab22-data/labels/NAME.json; --out must be outside the repo.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import known_groups_eval as kg  # noqa: E402
import label_pelvis as lp  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

MOVING_STATES = {sc.State.POSTURAL_REGULATION, sc.State.TRACTION}
STATIC_STATES = {sc.State.IMMOBILITY, sc.State.HOLD_INTERACTION}


def author_array(intervals, n) -> np.ndarray:
    """int array: 1 moving, 0 static, -1 unlabelled."""
    a = np.full(n, -1, int)
    for f, l, lab in intervals:
        a[f:l + 1] = 1 if lab == lp.MOVING else 0
    return a


def classifier_array(states) -> np.ndarray:
    return np.array([1 if s in MOVING_STATES else 0 if s in STATIC_STATES else -1 for s in states], int)


def runs(mask: np.ndarray):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            out.append((i, j)); i = j + 1
        else:
            i += 1
    return out


def tiou(a, b) -> float:
    inter = max(0, min(a[1], b[1]) - max(a[0], b[0]) + 1)
    union = (a[1] - a[0] + 1) + (b[1] - b[0] + 1) - inter
    return inter / union if union else 0.0


def score(author: np.ndarray, pred: np.ndarray) -> dict:
    lab = author >= 0
    known = lab & (pred >= 0)
    out = {"n_labelled": int(lab.sum()), "unknown_share_of_labelled": float((lab & (pred < 0)).sum() / lab.sum()) if lab.any() else np.nan,
           "frame_agreement": float((author[known] == pred[known]).mean()) if known.any() else np.nan}
    for cls, name in ((1, "moving"), (0, "static")):
        g, p = (author == cls) & known, (pred == cls) & known
        u = (g | p).sum()
        out[f"frame_iou_{name}"] = float((g & p).sum() / u) if u else np.nan
        gi, pi = runs(author == cls), runs(pred == cls)
        best = [max([tiou(g_, p_) for p_ in pi], default=0.0) for g_ in gi]
        out[f"n_author_intervals_{name}"] = len(gi)
        out[f"mean_best_tiou_{name}"] = float(np.mean(best)) if best else np.nan
        out[f"share_tiou_gt0_{name}"] = float(np.mean([b > 0 for b in best])) if best else np.nan
        out[f"share_tiou_ge05_{name}"] = float(np.mean([b >= 0.5 for b in best])) if best else np.nan
    return out


def score_grid(filled, author: np.ndarray, cfg: dict) -> list[dict]:
    g, p = cfg["grid"], cfg["primary"]
    rows = []
    for z in g["threshold_z"]:
        for D in g["min_state_duration_s"]:
            r = sc.classify_clip(filled, threshold_z=z, min_state_duration_s=D)
            rows.append({"threshold_z": z, "min_state_duration_s": "none" if D is None else D,
                         "primary": (z == p["threshold_z"] and D == p["min_state_duration_s"]), **score(author, classifier_array(r.states))})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--keypoints", required=True); ap.add_argument("--labels", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--first-frame", type=int); ap.add_argument("--last-frame", type=int)
    a = ap.parse_args(argv)
    cfg = kg.check_config()
    if kg.REPO in Path(a.out).expanduser().resolve().parents:
        raise SystemExit("--out must be outside the repo")
    joints = kg.slice_joints(metrics.load_keypoints_csv(Path(a.keypoints).expanduser()), a.first_frame, a.last_frame)
    n = len(next(iter(joints.values())).positions)
    sess = lp.load(a.labels, n)
    rows = score_grid(oh.fill_gaps(joints), author_array(sess.intervals(), n), cfg)
    with open(Path(a.out).expanduser(), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} cells (check only; no cell selected; the author decides before any group result)")


if __name__ == "__main__":
    main()
