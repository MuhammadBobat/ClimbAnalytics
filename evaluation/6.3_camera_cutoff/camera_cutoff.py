"""
Step 6.3 (exploratory): share of each own clip with a still camera, cut-off from the estimator's noise level. Rule in PROTOCOL.md (committed before counting).
  ~/venvs/climbanalytics-np232/bin/python camera_cutoff.py
Reads ~/lab22-data/exp/occl/shake/<clip>.npz (outside the repo). Writes camera_cutoff.csv, camera_cutoff_sensitivity.csv only (aggregates).
"""
from __future__ import annotations
import csv, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402

SHAKE = Path.home() / "lab22-data/exp/occl/shake"
K = 3.0
FIXED = (0.01, 0.03, 0.1, 0.3, 1.0)


def runs(mask):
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


def shares(keep, fps):
    n = len(keep)
    r = runs(keep)
    lens = [b - a + 1 for a, b in r]
    inrun = lambda sec: sum(l for l in lens if l >= sec * fps) / n
    return dict(share_kept=float(keep.sum() / n), longest_run_frames=max(lens) if lens else 0,
                longest_run_s=(max(lens) / fps) if lens else 0.0, share_in_runs_1s=inrun(1.0), share_in_runs_5s=inrun(5.0))


def main():
    main_rows, sens_rows = [], []
    for name in C.ALL:
        clip = C.load(name)
        z = np.load(SHAKE / f"{name}.npz")
        M, ok, fps = z["M"], z["ok"].astype(bool), float(z["fps"])
        n = int(z["n"])
        assert n == clip.n, (name, n, clip.n)
        hx = (clip.pos["left_hip"] + clip.pos["right_hip"]) / 2
        q = np.nanmedian(hx, axis=0)
        qh = np.array([q[0], q[1], 1.0])
        s = np.einsum("ktij,j->kti", M, qh)[:, :, :2] - q          # (3, n, 2): step displacement at q
        diff = (s[1] - s[2])[ok]
        sigma = float(max(np.sqrt(np.mean(diff[:, 0] ** 2)), np.sqrt(np.mean(diff[:, 1] ** 2))) / np.sqrt(2))
        d = np.hypot(s[0][:, 0], s[0][:, 1])
        d[0] = np.inf
        cut = K * sigma
        keep = ok & (d <= cut); keep[0] = False
        r = dict(clip=name, n_frames=n, fps=fps, sigma_px=sigma, cutoff_px_per_frame=cut, median_step_px=float(np.median(d[1:][ok[1:]])),
                 p95_step_px=float(np.percentile(d[1:][ok[1:]], 95)), **shares(keep, fps))
        main_rows.append(r)
        for c in FIXED:
            k2 = ok & (d <= c); k2[0] = False
            sens_rows.append(dict(clip=name, cutoff_px_per_frame=c, **shares(k2, fps)))
    for rows, fn in ((main_rows, "camera_cutoff.csv"), (sens_rows, "camera_cutoff_sensitivity.csv")):
        with open(HERE / fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
            for r in rows:
                w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(open(HERE / "camera_cutoff.csv").read())
    print(open(HERE / "camera_cutoff_sensitivity.csv").read())


if __name__ == "__main__":
    main()
