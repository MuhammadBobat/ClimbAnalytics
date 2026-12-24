"""
Step 4.1b (exploratory): state flicker produced by synthetic keypoint noise alone. Design fixed in PROTOCOL.md (committed before the run).
  ~/venvs/climbanalytics-np232/bin/python simulate.py [--reps 20] [--quick]
Writes flicker_by_cell.csv (clip x setting x T x D, aggregates over draws). No per-frame data is written.
"""
from __future__ import annotations
import argparse, csv, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402
from metrics import JointSeries  # noqa: E402

THRESHOLDS = [round(0.25 * i, 2) for i in range(17)]         # 0.0 .. 4.0
DURATIONS = [None, 0.1, 0.2, 0.3, 0.5, 1.0]
SETTINGS = {"m1_s2": (1.0, 2), "m0.5_s2": (0.5, 2), "m2_s2": (2.0, 2), "m1_s4": (1.0, 4)}
SEED = 20261224


def joint_jitter(joints, clip):
    """As evaluation/6.2_stabiliser/evaluate_stabiliser.py joint_jitter (copied, not imported: that module pulls in cv2 tooling)."""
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


def smooth_tracks(clip, sm):
    """dict joint -> (n,2) array: Gaussian-smoothed observed positions (gaps interpolated for smoothing only), NaN where not observed."""
    out = {}
    for j in C.BODY12:
        obs = clip.observed(j)
        idx = np.arange(clip.n)
        p = np.full((clip.n, 2), np.nan)
        for a in (0, 1):
            v = np.interp(idx, idx[obs], clip.pos[j][obs, a])
            p[:, a] = gaussian_filter1d(v, sm, mode="nearest")
        p[~obs] = np.nan
        out[j] = p
    return out


def joints_from(clip, tracks, noise=None):
    raw = clip.joints()
    out = dict(raw)
    for j in C.BODY12:
        p = tracks[j] if noise is None else tracks[j] + noise[j]
        pos = [(float(p[t, 0]), float(p[t, 1])) if not np.isnan(p[t, 0]) else None for t in range(clip.n)]
        out[j] = JointSeries(j, pos, raw[j].timestamps, raw[j].gap_reasons, raw[j].confidences)
    return out


def states_for(filled, times):
    """dict T -> raw state list (strings) at D=None, plus a function to smooth."""
    res = {}
    for T in THRESHOLDS:
        r = sc.classify_clip(filled, threshold_z=T, min_state_duration_s=None)
        res[T] = list(r.states)
    return res


def smoothed(states, times, D):
    return list(states) if D is None else list(sc.smooth_states(list(states), list(times), D)[0])


def runs(st):
    out, i = [], 0
    while i < len(st):
        j = i
        while j + 1 < len(st) and st[j + 1] == st[i]:
            j += 1
        out.append((st[i], i, j)); i = j + 1
    return out


def n_switch(st):
    u = sc.State.UNKNOWN
    return sum(1 for a, b in zip(st, st[1:]) if a != u and b != u and a != b)


def n_short(st, k):
    return sum(1 for s, a, b in runs(st) if s != sc.State.UNKNOWN and (b - a + 1) < k)


def disagree(a, b):
    u = sc.State.UNKNOWN
    pairs = [(x, y) for x, y in zip(a, b) if x != u and y != u]
    return (sum(1 for x, y in pairs if x != y) / len(pairs)) if pairs else np.nan


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=20); ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    rows, meta = [], []
    for ci, name in enumerate(C.ALL):
        clip = C.load(name)
        raw = clip.joints()
        sigma = joint_jitter(raw, clip)
        minutes = clip.n / clip.fps / 60
        real = states_for(oh.fill_gaps(raw), clip.times)
        meta.append(dict(clip=name, n_frames=clip.n, fps=clip.fps, torso_px=clip.torso, sigma_torso=sigma))
        print(name, "sigma", round(sigma, 5), flush=True)
        for si, (sname, (mult, sm)) in enumerate(SETTINGS.items()):
            tr = smooth_tracks(clip, sm)
            base = states_for(oh.fill_gaps(joints_from(clip, tr)), clip.times)
            acc = {}  # (T,D) -> lists over draws
            for rep in range(args.reps if not args.quick else 2):
                rng = np.random.default_rng([SEED, ci, si, rep])
                noise = {j: rng.normal(0.0, mult * sigma * clip.torso, size=(clip.n, 2)) for j in C.BODY12}
                noisy = states_for(oh.fill_gaps(joints_from(clip, tr, noise)), clip.times)
                for T in THRESHOLDS:
                    for D in DURATIONS:
                        n_, b_ = smoothed(noisy[T], clip.times, D), smoothed(base[T], clip.times, D)
                        d = acc.setdefault((T, D), dict(sw_n=[], sw_b=[], s3n=[], s3b=[], s6n=[], s6b=[], dis=[]))
                        d["sw_n"].append(n_switch(n_) / minutes); d["sw_b"].append(n_switch(b_) / minutes)
                        if D is None:
                            d["s3n"].append(n_short(n_, 3) / minutes); d["s3b"].append(n_short(b_, 3) / minutes)
                            d["s6n"].append(n_short(n_, 6) / minutes); d["s6b"].append(n_short(b_, 6) / minutes)
                        d["dis"].append(disagree(n_, b_))
            for (T, D), d in acc.items():
                r_ = smoothed(real[T], clip.times, D)
                sw_real = n_switch(r_) / minutes
                extra = np.array(d["sw_n"]) - np.array(d["sw_b"])
                row = dict(clip=name, setting=sname, noise_multiplier=mult, smooth_sd_frames=sm, threshold_z=T,
                           min_duration_s="none" if D is None else D,
                           sw_per_min_noisy=np.mean(d["sw_n"]), sw_per_min_baseline=np.mean(d["sw_b"]),
                           extra_sw_per_min=extra.mean(), extra_sw_per_min_sd=extra.std(ddof=1) if len(extra) > 1 else np.nan,
                           sw_per_min_real=sw_real, extra_over_real=(extra.mean() / sw_real) if sw_real > 0 else np.nan,
                           label_disagreement=np.nanmean(d["dis"]), label_disagreement_sd=np.nanstd(d["dis"], ddof=1) if len(d["dis"]) > 1 else np.nan)
                if D is None:
                    row.update(runs_lt3f_per_min_noisy=np.mean(d["s3n"]), runs_lt3f_per_min_baseline=np.mean(d["s3b"]),
                               runs_lt6f_per_min_noisy=np.mean(d["s6n"]), runs_lt6f_per_min_baseline=np.mean(d["s6b"]),
                               runs_lt3f_per_min_real=n_short(r_, 3) / minutes, runs_lt6f_per_min_real=n_short(r_, 6) / minutes)
                rows.append(row)
        print(" done", name, flush=True)
    fields = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    fn = "flicker_by_cell.csv" if not args.quick else "flicker_by_cell_quick.csv"
    with open(HERE / fn, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, (float, np.floating)) else v) for k, v in r.items()})
    with open(HERE / "jitter_used.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(meta[0])); w.writeheader()
        for m in meta:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in m.items()})
    print("wrote", fn)


if __name__ == "__main__":
    main()
