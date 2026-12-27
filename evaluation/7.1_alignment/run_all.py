"""Plan step 7.1 driver (exploratory, not pre-registered; DECISIONS.md D-070). Not wired into the app.

Photos: the author's own gym photos of the RULE-SETTING set only (evaluation/0.5.5/split.csv, set == rule_setting),
without the 14 `volumes` photos (reserved for one later check, D-039), so 120 photos; sRGB copies in
training/calibration_photos/srgb (main checkout, read only). No rule_checking photo and no detector test photo is read.

Stage 1  arm B detections on every photo (cached in the scratch folder).
Stage 2  real pairs: every pair inside one overlap group of split.csv (photos the 0.5.5 SIFT step joined as showing the
         same wall). Reference = a SIFT homography computed here (independent of holds). The colour gate is set from
         data: the 95th percentile of the Lab distance between holds that the SIFT homography pairs (same class, within
         1% of the diagonal). Then the hold method with that gate and without a gate, against SIFT.
Stage 3  synthetic: each photo warped by known homographies of five increasing sizes (rotation, scale, perspective;
         seeded); arm B re-run on the warped photo; B's detections then thinned (10%, 30%) and padded with false holds
         (same share). Errors against the known homography: mean corner reprojection error and hold-centre error.

usage: python run_all.py <scratch_dir> <out_dir> [<local_input_dir>]
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import pickle
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align  # noqa: E402

SPLIT = align.MAIN / "evaluation/0.5.5/split.csv"
SRGB = align.MAIN / "training/calibration_photos/srgb"
# The main checkout sits in an iCloud-synced folder whose files were evicted during the run (overnight job 4); an
# optional third argument names a local folder with split.csv (checked equal to git blob 455225e) and srgb_1600/
# (the same photos resized to LONG_SIDE with INTER_AREA, as read() does).
if len(sys.argv) > 3:
    SPLIT = Path(sys.argv[3]) / "split.csv"
    SRGB = Path(sys.argv[3]) / "srgb_1600"
LEVELS = {  # rotation (deg), scale change, corner jitter (share of width/height): perspective. No literature source.
    "L1": (2, 0.03, 0.01), "L2": (5, 0.08, 0.03), "L3": (10, 0.15, 0.06), "L4": (20, 0.25, 0.10), "L5": (30, 0.40, 0.15)}
CONDITIONS = {"clean": (0.0, 0.0), "drop10": (0.10, 0.0), "drop30": (0.30, 0.0),
              "drop10_false10": (0.10, 0.10), "drop30_false30": (0.30, 0.30)}
SEED = 20261226
LONG_SIDE = 1600  # every photo is resized to this long side first (INTER_AREA), so pixel errors share one scale


def read(pid: str) -> np.ndarray:
    im = cv2.imread(str(SRGB / f"{pid}.png"))
    f = LONG_SIDE / max(im.shape[:2])
    return cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else im


def photos() -> tuple[list[str], dict[str, list[str]]]:
    rows = list(csv.DictReader(open(SPLIT, newline="")))
    rs = [r for r in rows if r["set"].strip() == "rule_setting" and r["folder"] != "volumes"]
    groups: dict[str, list[str]] = {}
    for r in rs:
        groups.setdefault(r["group_id"], []).append(r["photo_id"])
    return [r["photo_id"] for r in rs], {k: v for k, v in groups.items() if len(v) > 1}


def true_h(shape, level: str, rng) -> np.ndarray:
    h, w = shape
    rot, ds, jit = LEVELS[level]
    th = math.radians(rot) * rng.choice([-1, 1])
    s = 1 + ds * rng.choice([-1, 1])
    c, sn = s * math.cos(th), s * math.sin(th)
    cx, cy = w / 2, h / 2
    S = np.array([[c, -sn, cx - c * cx + sn * cy], [sn, c, cy - sn * cx - c * cy], [0, 0, 1]])
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    dst = src + (rng.uniform(-1, 1, (4, 2)) * [jit * w, jit * h]).astype(np.float32)
    P = cv2.getPerspectiveTransform(src, dst)
    return P @ S


def thin(b: align.Holds, drop: float, false: float, rng) -> align.Holds:
    n = len(b.xy)
    keep = np.sort(rng.choice(n, n - int(round(drop * n)), replace=False)) if n else np.array([], int)
    xy, size, cls, lab = b.xy[keep], b.size[keep], b.cls[keep], b.lab[keep]
    nf = int(round(false * n))
    if nf and n:
        h, w = b.shape
        src = rng.choice(n, nf)
        xy = np.vstack([xy, np.c_[rng.uniform(0, w, nf), rng.uniform(0, h, nf)]])
        size = np.r_[size, b.size[src]]
        cls = np.r_[cls, b.cls[src]]
        lab = np.vstack([lab, b.lab[src]])
    return align.Holds(xy, size, cls, lab, b.shape)


def q(a) -> dict:
    a = np.asarray([x for x in a if x is not None and np.isfinite(x)], float)
    if not len(a):
        return {"n": 0}
    p = np.percentile(a, [10, 25, 50, 75, 90])
    return {"n": int(len(a)), "p10": float(p[0]), "p25": float(p[1]), "median": float(p[2]), "p75": float(p[3]),
            "p90": float(p[4]), "max": float(a.max())}


def sift_h(img_a, img_b):
    def small(im):
        f = 1200 / max(im.shape[:2])
        return cv2.cvtColor(cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), f
    ga, fa = small(img_a)
    gb, fb = small(img_b)
    sift = cv2.SIFT_create()
    ka, da = sift.detectAndCompute(ga, None)
    kb, db = sift.detectAndCompute(gb, None)
    if da is None or db is None:
        return None, 0, 0
    m = cv2.BFMatcher().knnMatch(da, db, k=2)
    good = [x[0] for x in m if len(x) == 2 and x[0].distance < 0.75 * x[1].distance]   # Lowe's ratio 0.75
    if len(good) < 4:
        return None, len(good), 0
    src = np.float32([ka[g.queryIdx].pt for g in good]) / fa
    dst = np.float32([kb[g.trainIdx].pt for g in good]) / fb
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, align.R2_FRAC * math.hypot(*img_b.shape[:2]))
    return H, len(good), int(inl.sum()) if inl is not None else 0


def main() -> None:
    scratch, out = Path(sys.argv[1]), Path(sys.argv[2])
    scratch.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    ids, groups = photos()
    det, names = align.load("cpu")
    cache_f = scratch / "holds_orig.pkl"
    holds = pickle.load(open(cache_f, "rb")) if cache_f.exists() else {}
    for pid in ids:
        if pid not in holds:
            holds[pid] = align.detect(det, read(pid))
    pickle.dump(holds, open(cache_f, "wb"))
    print(f"stage 1: {len(ids)} photos, {time.time() - t0:.0f}s", flush=True)

    # ---- stage 2: real pairs
    pair_rows, colour_d = [], []
    sift = {}
    for gid, members in sorted(groups.items()):
        for pa, pb in itertools.combinations(sorted(members), 2):
            ia, ib = read(pa), read(pb)
            H, n_good, n_inl = sift_h(ia, ib)
            sift[(pa, pb)] = (H, n_good, n_inl, ia.shape[:2], ib.shape[:2])
            a, b = holds[pa], holds[pb]
            if H is not None and len(a.xy) and len(b.xy):
                comp = align._compat(a, b, None)
                for i, j in align._pair_nearest(align._apply(H, a.xy), b, comp, align.R2_FRAC * math.hypot(*b.shape)):
                    colour_d.append(float(np.linalg.norm(a.lab[i] - b.lab[j])))
    gate = float(np.percentile(colour_d, 95)) if colour_d else None
    for (pa, pb), (H, n_good, n_inl, sa, sb) in sift.items():
        a, b = holds[pa], holds[pb]
        row = {"photo_a": pa, "photo_b": pb, "size_a": f"{sa[1]}x{sa[0]}", "size_b": f"{sb[1]}x{sb[0]}",
               "holds_a": len(a.xy), "holds_b": len(b.xy), "sift_ratio_matches": n_good, "sift_inliers": n_inl,
               "sift_scale": None}
        if H is not None:
            row["sift_scale"] = round(math.sqrt(abs(np.linalg.det(H[:2, :2] / H[2, 2]))), 3)
        for tag, g in (("gate", gate), ("nogate", None)):
            r = align.estimate(a, b, g, seed=SEED)
            row[f"{tag}_n_corr"] = r["n_corr"]
            row[f"{tag}_reason"] = r["reason"] or "ok"
            if r["H"] is not None and H is not None:
                diag = math.hypot(*sb)
                ce = align.corner_error(r["H"], H, sa)
                row[f"{tag}_corner_err_px"] = round(ce, 1)
                row[f"{tag}_corner_err_diag"] = round(ce / diag, 4)
                row[f"{tag}_hold_err_median_px"] = round(float(np.median(align.point_errors(r["H"], H, a.xy))), 1)
            else:
                row[f"{tag}_corner_err_px"] = row[f"{tag}_corner_err_diag"] = row[f"{tag}_hold_err_median_px"] = None
        pair_rows.append(row)
    keys = list(dict.fromkeys(k for r in pair_rows for k in r))
    with open(out / "real_pairs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(pair_rows)
    print(f"stage 2: {len(pair_rows)} pairs, gate {gate} from {len(colour_d)} SIFT-paired holds, {time.time() - t0:.0f}s",
          flush=True)

    # ---- stage 3: synthetic
    syn_f = scratch / "holds_warped.pkl"
    warped = pickle.load(open(syn_f, "rb")) if syn_f.exists() else {}
    rows = []
    for k, pid in enumerate(ids):
        img = None
        for li, lev in enumerate(LEVELS):
            rng = np.random.default_rng([SEED, k, li])
            if (pid, lev) not in warped:
                img = img if img is not None else read(pid)
                Ht = true_h(img.shape[:2], lev, rng)
                wimg = cv2.warpPerspective(img, Ht, (img.shape[1], img.shape[0]))
                warped[(pid, lev)] = (Ht, align.detect(det, wimg))
            Ht, b0 = warped[(pid, lev)]
            a = holds[pid]
            for ci, (cond, (drop, false)) in enumerate(CONDITIONS.items()):
                b = thin(b0, drop, false, np.random.default_rng([SEED, k, li, ci]))
                for tag, g in (("gate", gate), ("nogate", None)):
                    r = align.estimate(a, b, g, seed=SEED)
                    diag = math.hypot(*b.shape)
                    row = {"photo": pid, "level": lev, "condition": cond, "colour": tag, "holds_a": len(a.xy),
                           "holds_b_detected": len(b0.xy), "holds_b_used": len(b.xy), "n_corr": r["n_corr"],
                           "reason": r["reason"] or "ok", "corner_err_px": None, "corner_err_diag": None,
                           "hold_err_median_px": None, "hold_err_p90_px": None, "diag_px": round(diag, 1)}
                    if r["H"] is not None:
                        ce = align.corner_error(r["H"], Ht, a.shape)
                        pe = align.point_errors(r["H"], Ht, a.xy)
                        row.update(corner_err_px=round(ce, 2), corner_err_diag=round(ce / diag, 5),
                                   hold_err_median_px=round(float(np.median(pe)), 2),
                                   hold_err_p90_px=round(float(np.percentile(pe, 90)), 2))
                    rows.append(row)
        if k % 20 == 19:
            pickle.dump(warped, open(syn_f, "wb"))
            print(f"stage 3: {k + 1}/{len(ids)} photos, {time.time() - t0:.0f}s", flush=True)
    pickle.dump(warped, open(syn_f, "wb"))
    with open(out / "synthetic_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # summaries: by level x condition x colour, all photos and photos with >= 15 holds in A
    summ = []
    for lev in LEVELS:
        for cond in CONDITIONS:
            for tag in ("gate", "nogate"):
                for sub, mn in (("all", 0), ("A>=8 holds", 8), ("A>=15 holds", 15)):
                    rr = [r for r in rows if r["level"] == lev and r["condition"] == cond and r["colour"] == tag
                          and r["holds_a"] >= mn]
                    ok = [r for r in rr if r["corner_err_px"] is not None]
                    ce, cd, he = (q([r[c] for r in ok]) for c in ("corner_err_px", "corner_err_diag", "hold_err_median_px"))
                    summ.append({"level": lev, "condition": cond, "colour": tag, "subset": sub, "n_photos": len(rr),
                                 "n_with_H": len(ok),
                                 "n_corner_err_over_1pct_diag": sum(1 for r in ok if r["corner_err_diag"] > 0.01),
                                 "corner_err_px_median": ce.get("median"), "corner_err_px_p90": ce.get("p90"),
                                 "corner_err_diag_median": cd.get("median"), "corner_err_diag_p90": cd.get("p90"),
                                 "hold_err_px_median": he.get("median"), "hold_err_px_p90": he.get("p90")})
    with open(out / "synthetic_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    meta = {"photos": len(ids), "groups": {k: v for k, v in groups.items()}, "colour_gate_lab": gate,
            "colour_gate_n_pairs": len(colour_d), "colour_gate_rule": "p95 of Lab distance of SIFT-paired holds (real pairs)",
            "levels": LEVELS, "conditions": CONDITIONS, "seed": SEED, "class_names": names,
            "settings": {"R1_FRAC": align.R1_FRAC, "R2_FRAC": align.R2_FRAC, "N_ITER": align.N_ITER,
                         "SCALE_RANGE": align.SCALE_RANGE, "conf": align.hd.DEFAULT_DETECTOR_CONF},
            "checkpoint": str(align.CKPT), "long_side_px": LONG_SIDE, "seconds": round(time.time() - t0)}
    (out / "run_meta.json").write_text(json.dumps(meta, indent=1, default=str) + "\n")
    print("done", time.time() - t0)


if __name__ == "__main__":
    main()
