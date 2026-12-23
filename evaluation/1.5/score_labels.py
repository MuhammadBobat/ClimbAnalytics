"""
E1 step 2: score the finalists against the author's pelvis clicks (exploratory, post hoc, not pre-registered).

RULE (fixed here, before any label file was read; no pass threshold is set, only shares and counts are reported):
  Labels: ~/lab22-data/labels/<alias>.csv from label_climber.py (frame, status click / skip / sitter, x, y). About 60
  labelled frames on two takes, one labeller. Frames with status skip mean "climber not visible".
  Tracked box of a combination on a frame = the box the pose model was run on, if at least 6 joints reached confidence
  0.3 (the same definition as pose_eval.py); otherwise no box. Boxes come from ~/lab22-data/exp/pose/<run>/<take>.csv.
  Runs scored: BASE_vit (current pipeline: YOLOv8n at 640 + D-027), A_vit_sk, A_vit and B_vit (the finalists of
  REPORT.md).
  On every frame with status click, each frame falls in exactly one category:
    missing        no tracked box
    on_climber     box exists and the click is inside it, and the sitter point (if marked) is not inside it
    both           box exists and contains both the click and the sitter point
    on_sitter      box exists and contains the sitter point but not the click
    neither        box exists and contains neither
  Headline shares per combination and take (denominator = labelled click frames): missing, on climber (= on_climber +
  both, i.e. the click is inside the box), on sitter only (= on_sitter), neither. "both" and the other categories are
  also given as counts. Also reported: the click distance in box heights = distance from the click to the box centre
  divided by the box height (median and 90th percentile over frames with a box; the pelvis sits below the box centre,
  so this is a relative, not an absolute, measure); and the number of skip frames on which a box exists (a box where
  the labeller saw no climber).
  The seated-person position is one clicked point per take; if none was marked, on_sitter and both are not computed
  for that take. A click inside the box is not proof that the box is the right person, only that the pelvis is in it.
  Added after the first scoring run (post hoc, at the author's request): on skip frames that have a box, whether the box
  contains the sitter point (counts only; Uniandes only, since no sitter was marked on Minnesota). By the author's account
  the skip frames are the climber (Uniandes: on the floor, top half visible; Minnesota: walking up to the wall), not a wrong
  person, so a box on them is not by itself an error.
  Nothing here is a test: no threshold, no pass/fail.

Usage (after the author's label files exist; do not run before):
  e1-detectors/bin/python score_labels.py
  Optional: --labels-dir, --exp-dir (the pose-run folder root, used by the synthetic check) and --out-prefix.
Output: evaluation/1.5/LABELLED.md and evaluation/1.5/labelled_scores.csv. Counts and shares only: no frames, no ids.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
RUNS = ["BASE_vit", "A_vit_sk", "A_vit", "B_vit"]
DESC = {
    "BASE_vit": "current pipeline: YOLOv8n at 640 + D-027 gated lock (gate 0.25) + ViTPose-L",
    "A_vit_sk": "YOLOv8l-pose boxes at 640 + gated lock (gate 0.5) + previous-skeleton box + ViTPose-L",
    "A_vit": "YOLOv8l-pose boxes at 640 + gated lock (gate 0.5) + ViTPose-L",
    "B_vit": "RT-DETR-x at 640 + gated lock (gate 0.5, tallest on acquisition) + ViTPose-L",
}
TAKES = {"uniandes": "uniandes_A", "minnesota": "minnesota_A"}


def read_labels(path: Path):
    clicks, skips, sitter = {}, [], None
    for r in csv.DictReader(open(path)):
        f = int(r["frame"])
        if r["status"] == "click":
            clicks[f] = (float(r["x"]), float(r["y"]))
        elif r["status"] == "skip":
            skips.append(f)
        elif r["status"] == "sitter":
            sitter = (float(r["x"]), float(r["y"]))
    return clicks, skips, sitter


def read_boxes(path: Path) -> dict[int, tuple[float, float, float, float]]:
    """Box per frame where the pose model was run and at least 6 joints reached 0.3."""
    out = {}
    for r in csv.DictReader(open(path)):
        if r["bx"] == "" or r["x0"] == "":
            continue
        n_ok = sum(1 for k in range(17) if float(r[f"c{k}"]) >= 0.3)
        if n_ok >= 6:
            out[int(r["frame"])] = (float(r["bx"]), float(r["by"]), float(r["bw"]), float(r["bh"]))
    return out


def inside(p, b) -> bool:
    return b[0] <= p[0] <= b[0] + b[2] and b[1] <= p[1] <= b[1] + b[3]


def score(clicks, skips, sitter, boxes) -> dict:
    cat = dict(missing=0, on_climber=0, both=0, on_sitter=0, neither=0)
    dist = []
    for f, p in clicks.items():
        b = boxes.get(f)
        if b is None:
            cat["missing"] += 1
            continue
        ic = inside(p, b)
        isit = sitter is not None and inside(sitter, b)
        cat["both" if (ic and isit) else "on_climber" if ic else "on_sitter" if isit else "neither"] += 1
        dist.append(math.hypot(p[0] - (b[0] + b[2] / 2), p[1] - (b[1] + b[3] / 2)) / b[3])
    n = len(clicks)
    dist.sort()
    return dict(n_click_frames=n, n_skip_frames=len(skips), skip_with_box=sum(1 for f in skips if f in boxes),
                skip_box_on_sitter=sum(1 for f in skips if f in boxes and sitter is not None and inside(sitter, boxes[f])),
                sitter_marked=int(sitter is not None), **cat,
                share_missing=cat["missing"] / n if n else float("nan"),
                share_on_climber=(cat["on_climber"] + cat["both"]) / n if n else float("nan"),
                share_on_sitter_only=cat["on_sitter"] / n if n else float("nan"),
                share_neither=cat["neither"] / n if n else float("nan"),
                dist_median=statistics.median(dist) if dist else float("nan"),
                dist_p90=dist[min(len(dist) - 1, int(0.9 * len(dist)))] if dist else float("nan"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels-dir", default=str(HOME / "lab22-data/labels"))
    ap.add_argument("--exp-dir", default=str(HOME / "lab22-data/exp"))
    ap.add_argument("--out-prefix", default=str(HERE / "labelled"))
    a = ap.parse_args()
    ld, ed = Path(a.labels_dir), Path(a.exp_dir)
    missing = [f"{al}.csv" for al in TAKES.values() if not (ld / f"{al}.csv").exists()]
    if missing:
        sys.exit(f"label files not found in {ld}: {', '.join(missing)}; nothing scored")
    rows, labelinfo = [], {}
    for take, alias in TAKES.items():
        clicks, skips, sitter = read_labels(ld / f"{alias}.csv")
        labelinfo[take] = (len(clicks), len(skips), sitter is not None)
        for run in RUNS:
            boxes = read_boxes(ed / "pose" / run / f"{take}.csv")
            rows.append(dict(run=run, take=take, **score(clicks, skips, sitter, boxes)))
    fields = list(rows[0].keys())
    csv_path = Path(a.out_prefix + "_scores.csv")
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
    fm = lambda x, n=3: "n/a" if x != x else f"{x:.{n}f}"  # noqa: E731
    total = sum(v[0] + v[1] for v in labelinfo.values())
    info = ", ".join(f"{t}: {v[0]} clicks, {v[1]} skips, sitter " + ("marked" if v[2] else "not marked")
                     for t, v in labelinfo.items())
    md = ["# E1 labelled scoring", "",
          "**Exploratory, post hoc, not pre-registered.** The labels cover about "
          f"{total} frames on two takes ({info}), "
          "all by one labeller (the author). No threshold was set and none is applied: only shares and counts are reported. "
          "No frames or ids appear here. The rule is in the header of `score_labels.py`, written before the labels were read.", "",
          "A click inside a box means the pelvis is in the box, not that the box is on the right person in every case; the sitter point is one click per take.", "",
          "| run | take | click frames | missing | on climber | on sitter only | neither | both (in on-climber) | skip frames with a box | of those, box contains the sitter mark | click distance median / p90 (box heights) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        n = r["n_click_frames"]
        md.append(f"| {r['run']} | {r['take']} | {n} | {r['missing']} ({fm(r['share_missing'])}) | "
                  f"{r['on_climber'] + r['both']} ({fm(r['share_on_climber'])}) | {r['on_sitter']} ({fm(r['share_on_sitter_only'])}) | "
                  f"{r['neither']} ({fm(r['share_neither'])}) | {r['both']} | {r['skip_with_box']} of {r['n_skip_frames']} | "
                  f"{r['skip_box_on_sitter'] if r['sitter_marked'] else 'n/a (no sitter marked)'} | "
                  f"{fm(r['dist_median'])} / {fm(r['dist_p90'])} |")
    md += ["", "Skip frames: by the author's account (added after the first run, post hoc) the 3 Uniandes skips are the climber on the floor "
           "with only the top half visible and the 2 Minnesota skips are the climber walking up to the wall, so they are the climber, not a wrong person.", "",
           "Runs: " + "; ".join(f"`{k}` = {v}" for k, v in DESC.items()) + ".", "",
           "Tracked box = the box the pose model was run on, kept only if at least 6 joints reached confidence 0.3. "
           "Source files: `labelled_scores.csv` (same numbers), pose runs in `~/lab22-data/exp/pose/` (outside the repo)."]
    md_path = HERE / "LABELLED.md" if a.out_prefix == str(HERE / "labelled") else Path(a.out_prefix + ".md")
    md_path.write_text("\n".join(md) + "\n")
    print("wrote", csv_path)


if __name__ == "__main__":
    main()
