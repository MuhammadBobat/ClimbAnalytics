"""
Reference noise scales per clip (step 6.2, protocol part a): the 5.1a estimators (evaluation/5.1a/measure_noise.py) applied here to the
working CoM of the E1-combination keypoints (gap-filled by D-030), for all seven clips (the two takes are not in 5.1a). Own-clip values
of 5.1a are in evaluation/5.1a/noise_estimates.csv (older YOLOv8n lock keypoints) and are the ones the protocol names for own clips;
the recomputed own-clip values are shown next to them as a consistency check.
"""
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402


def estimate(name, joints=None):
    clip = C.load(name)
    joints = joints if joints is not None else clip.joints()
    filled = oh.fill_gaps(joints)
    com = metrics.compute_com_working(oh.as_joint_series(filled, joints), "male")
    xy = np.array([p if p is not None else (np.nan, np.nan) for p in com.positions], float)
    tier3 = np.zeros(clip.n, bool)
    for f in filled.values():
        tier3 |= np.array([fl == oh.Flag.TIER3 for fl in f.flags])
    L = int(round(clip.fps))
    ws = [(s, s + L - 1) for s in range(0, clip.n - L + 1, L) if not np.isnan(xy[s:s + L, 0]).any() and not tier3[s:s + L].any()]
    pk = []
    for a, b in ws:
        v = np.hypot(*np.diff(xy[a:b + 1], axis=0).T) * clip.fps
        pk.append(v.max() / clip.torso)
    thr = np.percentile(pk, 100 / 3)
    slow = [w for w, p in zip(ws, pk) if p <= thr]
    ss, nres, d2 = 0.0, 0, []
    for a, b in slow:
        t = clip.times[a:b + 1] - clip.times[a]
        for ax in (0, 1):
            y = xy[a:b + 1, ax]
            r = y - np.polyval(np.polyfit(t, y, 3), t)
            ss += float(np.sum(r * r)); nres += len(y) - 4
            d2.extend(np.diff(y, 2).tolist())
    d2 = np.asarray(d2)
    sd = (ss / nres) ** 0.5
    sg = 1.4826 * np.median(np.abs(d2 - np.median(d2))) / 6 ** 0.5
    return dict(clip=name, n_windows=len(ws), n_slow=len(slow), torso_px=clip.torso, resid_sd_torso=sd / clip.torso, d2_sigma_torso=sg / clip.torso)


if __name__ == "__main__":
    rows = [estimate(n) for n in C.ALL]
    five = {r["clip"]: r for r in csv.DictReader(open(HERE.parent / "5.1a/noise_estimates.csv"))}
    with open(HERE / "reference_noise.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["clip", "n_1s_windows", "n_slow", "torso_px", "resid_sd_torso_recomputed", "d2_sigma_torso_recomputed",
                    "resid_sd_torso_5.1a", "d2_sigma_torso_5.1a", "resid_sd_torso_used", "d2_sigma_torso_used", "source_used"])
        for r in rows:
            f51 = five.get(r["clip"])
            used = (float(f51["resid_sd_torso"]), float(f51["d2_sigma_torso"]), "5.1a") if f51 else (r["resid_sd_torso"], r["d2_sigma_torso"], "recomputed here")
            w.writerow([r["clip"], r["n_windows"], r["n_slow"], f"{r['torso_px']:.2f}", f"{r['resid_sd_torso']:.5f}", f"{r['d2_sigma_torso']:.5f}",
                        f51["resid_sd_torso"] if f51 else "", f51["d2_sigma_torso"] if f51 else "", f"{used[0]:.5f}", f"{used[1]:.5f}", used[2]])
    print(open(HERE / "reference_noise.csv").read())
