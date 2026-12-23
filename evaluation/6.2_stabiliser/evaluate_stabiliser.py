"""
Step 6.2 c): test of the optional stabiliser (exploratory). For every clip: keypoint jitter, CoM noise and downstream measures before and after the
correction (mode "shake" and mode "full"); on the clips without shake, the identity check (the correction should change nothing beyond the
estimator floor). Writes stabiliser_before_after.csv. No per-frame data is written.
  ~/venvs/climbanalytics-np232/bin/python evaluate_stabiliser.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import shake_lib as S  # noqa: E402
import stabilise as ST  # noqa: E402
from analyze_shake import pipeline  # noqa: E402
from estimate_motion import OUT  # noqa: E402
from reference_noise import estimate as com_noise  # noqa: E402


def joint_jitter(joints, clip):
    """Pooled MAD-scaled sd of second differences (px / sqrt 6, torso lengths) over the slowest third of fully-observed 1 s tiles of each of the 12 body joints."""
    L = int(round(clip.fps))
    d2 = []
    for j in C.BODY12:
        p = np.array([q if q is not None else (np.nan, np.nan) for q in joints[j].positions], float)
        tiles = [(s, s + L) for s in range(0, clip.n - L + 1, L) if not np.isnan(p[s:s + L, 0]).any()]
        if len(tiles) < 3:
            continue
        pk = [np.hypot(*np.diff(p[a:b], axis=0).T).max() for a, b in tiles]
        thr = np.percentile(pk, 100 / 3)
        for (a, b), v in zip(tiles, pk):
            if v <= thr:
                d2 += np.diff(p[a:b], 2, axis=0).ravel().tolist()
    d2 = np.asarray(d2)
    return 1.4826 * np.median(np.abs(d2 - np.median(d2))) / np.sqrt(6) / clip.torso


def main():
    crit = {r["clip"]: r for r in csv.DictReader(open(HERE / "criterion_per_clip.csv"))}
    rows = []
    for name in C.ALL:
        clip = C.load(name)
        motion = ST.load_motion(OUT / f"{name}.npz")
        j0 = clip.joints()
        xy0, pel0, st0 = pipeline(j0, clip.fps)
        base = dict(clip=name, needed=crit[name]["NEEDED"], torso_px=clip.torso)
        n0 = com_noise(name, j0)
        base0 = dict(joint_jitter_torso=joint_jitter(j0, clip), com_resid_sd_torso=n0["resid_sd_torso"], com_d2_sigma_torso=n0["d2_sigma_torso"])
        rows.append({**base, "mode": "off", **base0})
        for mode in ("shake", "full"):
            js = ST.maybe_stabilise(j0, motion, True, mode)
            xy1, pel1, st1 = pipeline(js, clip.fps)
            n1 = com_noise(name, js)
            kn = (st0 != "unknown") & (st1 != "unknown")
            dcom = np.hypot(*(xy1 - xy0).T) / clip.torso
            dpel = np.abs(pel1 - pel0) / clip.torso
            maxmove = max(np.nanmax(np.hypot(*(np.array([p if p is not None else (np.nan, np.nan) for p in js[j].positions]) -
                                                np.array([p if p is not None else (np.nan, np.nan) for p in j0[j].positions])).T)) for j in C.BODY12)
            rows.append({**base, "mode": mode, "joint_jitter_torso": joint_jitter(js, clip), "com_resid_sd_torso": n1["resid_sd_torso"],
                         "com_d2_sigma_torso": n1["d2_sigma_torso"],
                         "max_keypoint_move_px": float(maxmove), "com_change_median_torso": float(np.nanmedian(dcom)), "com_change_p95_torso": float(np.nanpercentile(dcom, 95)),
                         "pelvis_speed_change_median_torso_per_s": float(np.nanmedian(dpel)), "pelvis_speed_change_p95_torso_per_s": float(np.nanpercentile(dpel, 95)),
                         "pelvis_speed_median_before_torso_per_s": float(np.nanmedian(pel0 / clip.torso)),
                         "label_change_share": float(np.mean(st0[kn] != st1[kn])), "n_labels_changed": int((st0[kn] != st1[kn]).sum()), "n_labels_compared": int(kn.sum())})
        print(name, flush=True)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(HERE / "stabiliser_before_after.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n"); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
