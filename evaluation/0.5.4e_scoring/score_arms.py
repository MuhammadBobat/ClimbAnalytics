"""
Scoring protocol (evaluation/0.5.4e_scoring/PROTOCOL.md, D-043) step 2: score the arms on Set 1 and Set 2. Scoring only.
Per-photo true-positive matrices come from ultralytics' own SegmentationValidator (a subclass that only records them and
relabels predicted descent_hold as hold where the ground truth has no descent_hold); metrics from ultralytics'
ap_per_class; bootstrap and same-object comparison as in the protocol.

usage (repo root): ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.4e_scoring/score_arms.py --work <dir> [--arms B BV B2 B3]
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import pickle
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
import hold_detection as hd  # noqa: E402
from ultralytics import YOLO  # noqa: E402
from ultralytics.models.yolo.segment import SegmentationValidator  # noqa: E402
from ultralytics.utils.metrics import ap_per_class  # noqa: E402

ARMS = {"B": ("own-volumes", "training/checkpoints/b/weights/best.pt"),
        "BV": ("external-volumes", "training/checkpoints/bv/weights/best.pt"),
        "B2": ("own-volumes repeat", "training/checkpoints/b2/weights/best.pt"),
        "B3": ("own-volumes seed 1", "training/checkpoints/b3/weights/best.pt")}
CLASSES = ["hold", "descent_hold", "volume"]
N_BOOT, SEED = 1000, 20261222
PAIRS = [("BV", "B"), ("B2", "B"), ("BV", "B2"), ("B3", "B"), ("BV", "B3")]  # first minus second


class Recorder(SegmentationValidator):
    """Records per-photo stats; relabels a predicted descent_hold as hold when `remap` is set."""
    remap = False

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.names_seen = []

    def postprocess(self, preds):
        out = super().postprocess(preds)
        if self.remap:
            for o in out:
                o["cls"] = torch.where(o["cls"] == 1, torch.zeros_like(o["cls"]), o["cls"])
        return out

    def update_metrics(self, preds, batch):
        self.names_seen.extend(Path(f).name for f in batch["im_file"])
        super().update_metrics(preds, batch)

    def get_stats(self):
        self.captured = {k: list(v) for k, v in self.metrics.stats.items()}
        return super().get_stats()


def run_val(ckpt: Path, data: Path, remap: bool, tmp: Path) -> list[dict]:
    """One dict per photo: name, tp, tp_m, conf, pred_cls, target_cls."""
    model = YOLO(str(ckpt))
    v = Recorder(args=dict(model=str(ckpt), data=str(data), imgsz=1024, batch=1, conf=0.001, iou=0.7, device="cpu",
                           split="val", rect=True, plots=False,  # rect=True as ultralytics Model.val sets it
                            verbose=False, project=str(tmp), name="val", exist_ok=True, workers=0))
    v.remap = remap
    v(model=model.model)
    c, n = v.captured, len(v.names_seen)
    assert all(len(c[k]) == n for k in ("tp", "tp_m", "conf", "pred_cls", "target_cls")), (n, {k: len(x) for k, x in c.items()})
    return [dict(name=v.names_seen[i], **{k: c[k][i] for k in ("tp", "tp_m", "conf", "pred_cls", "target_cls")}) for i in range(n)]


def metrics(imgs: list[dict]) -> dict:
    """{class: {'box': (mAP50-95, R, P), 'mask': (...), 'n': objects}} from pooled per-photo stats."""
    cat = lambda k: np.concatenate([im[k] for im in imgs], 0) if imgs else np.zeros(0)
    tcls = cat("target_cls")
    out = {}
    for kind, key in (("box", "tp"), ("mask", "tp_m")):
        tp = np.concatenate([im[key] for im in imgs], 0) if imgs else np.zeros((0, 10), bool)
        r = ap_per_class(tp, cat("conf"), cat("pred_cls"), tcls, plot=False)
        p, rec, ap, cls = r[2], r[3], r[5], r[6]
        for j, c in enumerate(cls.astype(int)):
            out.setdefault(CLASSES[c], {"n": int((tcls == c).sum())})[kind] = (float(ap[j].mean()), float(rec[j]), float(p[j]))
    return out


def clusters_of(imgs, cluster_of):
    cl = {}
    for i, im in enumerate(imgs):
        cl.setdefault(cluster_of(im["name"]), []).append(i)
    return list(cl.values())


def bootstrap(per_arm: dict, clusters: list[list[int]]):
    """Same resamples for every arm. Returns {arm: [metrics dict per resample]}."""
    rng = np.random.default_rng(SEED)
    out = {a: [] for a in per_arm}
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(clusters), len(clusters))
        idx = [i for k in pick for i in clusters[k]]
        for a, imgs in per_arm.items():
            out[a].append(metrics([imgs[i] for i in idx]))
    return out


def ci(vals):
    v = np.array([x for x in vals if x == x])
    return (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) if len(v) > 20 else (float("nan"), float("nan"))


def poly_masks(lab: Path, shape):
    H, W = shape[:2]
    out = []
    for line in lab.read_text().splitlines():
        t = line.split()
        if t:
            pts = np.array(t[1:], float).reshape(-1, 2) * [W, H]
            out.append((int(t[0]), hd._polygon_mask(shape, [(x, y) for x, y in pts])))
    return out


def same_object(arm_det, ckpt: Path, work: Path, part: str, remap: bool, dev: str) -> list[dict]:
    det = arm_det
    rows = []
    for img in sorted((work / part / "images").iterdir()):
        im = cv2.imread(str(img))
        gts = poly_masks(work / part / "labels" / f"{img.stem}.txt", im.shape)
        dets = hd.detect_holds_in_frame(det, im, hd.DEFAULT_DETECTOR_CONF, dev)
        pm = [(0 if (remap and cid == 1) else cid, hd._polygon_mask(im.shape, poly)) for cid, poly, _, _ in dets]
        for k, (gc, gm) in enumerate(gts):
            best_same = 0.0
            ga = gm.sum()
            for pc, m in pm:
                if pc != gc:
                    continue
                inter = np.logical_and(gm, m).sum()
                iou = inter / max(1, ga + m.sum() - inter)
                best_same = max(best_same, iou)
            rows.append(dict(photo=img.name, obj=k, cls=CLASSES[gc], best_iou_same_class=round(float(best_same), 4),
                             found=int(best_same >= 0.5)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--arms", nargs="+", default=["B", "BV", "B2", "B3"])
    ap.add_argument("--quick", action="store_true", help="no bootstrap (for the reproduction check)")
    a = ap.parse_args()
    arms = [x for x in a.arms if (REPO / ARMS[x][1]).exists()]
    skipped = [x for x in a.arms if x not in arms]
    ext_clusters = {r["file"]: int(r["cluster"]) for r in csv.DictReader(open(HERE / "set2_photos.csv"))}
    cache = a.work / "val_cache.pkl"
    store = pickle.load(open(cache, "rb")) if cache.exists() else {}
    parts = [("calib", True), ("owntest", False), ("ext", True)]
    for arm in arms:
        for part, remap in parts:
            if (arm, part) in store:
                continue
            print("val", arm, part, flush=True)
            store[(arm, part)] = run_val(REPO / ARMS[arm][1], a.work / f"{part}.yaml", remap, a.work / "val_runs")
            pickle.dump(store, open(cache, "wb"))

    # ---- reproduction check on the committed 5-photo own test tables
    rep = []
    for arm, f in (("B", "evaluation/0.5.4a/test_B.csv"), ("BV", "evaluation/0.5.4a_bv/test_BV.csv"),
                   ("B", "evaluation/env_numpy_fix/rescore_0.5.4a/new_env_test_B.csv")):  # last: same checkpoint re-scored on this Mac
        if arm not in arms:
            continue
        m = metrics(store[(arm, "owntest")])
        for r in csv.DictReader(open(REPO / f)):
            if r["class"] in m and r["type"] in m[r["class"]]:
                mine = m[r["class"]][r["type"]][0]
                rep.append(dict(source=f, arm=arm, cls=r["class"], kind=r["type"], committed=float(r["mAP50-95"]), mine=round(mine, 4),
                                diff=round(mine - float(r["mAP50-95"]), 4)))
    with open(HERE / "reproduction_check.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["source", "arm", "cls", "kind", "committed", "mine", "diff"]); w.writeheader(); w.writerows(rep)
    print("reproduction max |diff|:", max((abs(r["diff"]) for r in rep), default=None))
    if a.quick:
        return

    sets = {"Set 1 own gym (calibration + own test)": ("s1", lambda arm: store[(arm, "calib")] + store[(arm, "owntest")],
                                                       lambda n: n),
            "Set 2 external held out": ("s2", lambda arm: store[(arm, "ext")], lambda n: ext_clusters[n])}
    rows, diffs = [], []
    for sname, (sid, get, cluster_of) in sets.items():
        per_arm = {x: get(x) for x in arms}
        base = per_arm[arms[0]]
        cl = clusters_of(base, cluster_of)
        point = {x: metrics(per_arm[x]) for x in arms}
        boots = bootstrap(per_arm, cl)
        for x in arms:
            for c, d in point[x].items():
                for kind in ("box", "mask"):
                    for mi, mname in enumerate(("mAP50-95", "recall", "precision")):
                        cis = ci([b[c][kind][mi] for b in boots[x] if c in b and kind in b[c]])
                        rows.append(dict(set=sname, arm=ARMS[x][0], run=x, cls=c, kind=kind, metric=mname,
                                         value=round(d[kind][mi], 4), ci_lo=round(cis[0], 4), ci_hi=round(cis[1], 4),
                                         photos=len(per_arm[x]), clusters=len(cl), objects=d["n"]))
        for p, q in PAIRS:
            if p in arms and q in arms:
                for c in point[p]:
                    for kind in ("box", "mask"):
                        dv = [bp[c][kind][0] - bq[c][kind][0] for bp, bq in zip(boots[p], boots[q])
                              if c in bp and c in bq and kind in bp[c] and kind in bq[c]]
                        lo, hi = ci(dv)
                        diffs.append(dict(set=sname, comparison=f"{ARMS[p][0]} minus {ARMS[q][0]}", cls=c, kind=kind,
                                          metric="mAP50-95", diff=round(point[p][c][kind][0] - point[q][c][kind][0], 4),
                                          ci_lo=round(lo, 4), ci_hi=round(hi, 4)))
        # subsets (point estimates only)
        if sid == "s1":
            for part, nm in (("calib", "22 calibration photos"), ("owntest", "5 own test photos")):
                for x in arms:
                    for c, d in metrics(store[(x, part)]).items():
                        for kind in ("box", "mask"):
                            rows.append(dict(set=f"Set 1 part: {nm}", arm=ARMS[x][0], run=x, cls=c, kind=kind, metric="mAP50-95",
                                             value=round(d[kind][0], 4), ci_lo="", ci_hi="", photos=len(store[(x, part)]),
                                             clusters="", objects=d["n"]))
    for fn, rs in (("scores.csv", rows), ("paired_differences.csv", diffs)):
        with open(HERE / fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0])); w.writeheader(); w.writerows(rs)

    # ---- same-object comparison (runtime path, conf 0.5, mask IoU >= 0.5)
    dev = "cpu"
    found = {}
    for x in arms:
        det = YOLO(str(REPO / ARMS[x][1]))
        for part, remap in parts:
            for r in same_object(det, REPO / ARMS[x][1], a.work, part, remap, dev):
                found.setdefault((part, r["photo"], r["obj"], r["cls"]), {})[x] = r
    objs = []
    for (part, photo, obj, cls), d in sorted(found.items()):
        objs.append(dict(set="s2" if part == "ext" else "s1", part=part, photo=photo, obj=obj, cls=cls,
                         **{f"found_{x}": d[x]["found"] for x in arms}, **{f"iou_{x}": d[x]["best_iou_same_class"] for x in arms}))
    with open(HERE / "same_object_per_object.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(objs[0])); w.writeheader(); w.writerows(objs)
    so = []
    for sid in ("s1", "s2"):
        for c in CLASSES:
            sel = [o for o in objs if o["set"] == sid and o["cls"] == c]
            if not sel:
                continue
            for p, q in PAIRS:
                if p in arms and q in arms:
                    both = sum(o[f"found_{p}"] and o[f"found_{q}"] for o in sel)
                    only_p = sum(o[f"found_{p}"] and not o[f"found_{q}"] for o in sel)
                    only_q = sum(o[f"found_{q}"] and not o[f"found_{p}"] for o in sel)
                    neither = len(sel) - both - only_p - only_q
                    pv = binomtest(only_p, only_p + only_q, 0.5).pvalue if only_p + only_q else 1.0
                    so.append(dict(set=sid, cls=c, first=ARMS[p][0], second=ARMS[q][0], objects=len(sel), both_found=both,
                                   only_first=only_p, only_second=only_q, neither=neither, sign_test_p=round(pv, 4)))
    with open(HERE / "same_object.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(so[0])); w.writeheader(); w.writerows(so)
    (HERE / "run_info.json").write_text(json.dumps(dict(arms=arms, skipped_missing_checkpoint=skipped, n_boot=N_BOOT, seed=SEED,
        checkpoints={x: ARMS[x][1] for x in arms}), indent=1))
    print("done", arms, "skipped", skipped)


if __name__ == "__main__":
    main()
