"""
Step 4.1 (D-004a), label-free sensitivity sweep of THRESHOLD_Z (exploratory; no group labels used; NO threshold is chosen here).
Runs state_classifier.classify_clip on the five own clips (whole clips) and the two Ego-Exo4D cam03 takes (E1 scoring window: no climb window
is defined yet, so the window used for the E1 tracker scoring is used; outside it the tracker is not on the climber) over a grid of thresholds.
Input per clip: the production gap fill (occlusion_handling.fill_gaps, D-030) of the E1 combination's keypoints. No smoothing (min duration None):
the raw per-frame states are what the threshold alone produces.
Grid rule (fixed here before the sweep): from the pooled 25th percentile of the z-scores (rounded down to 0.1) to the pooled 99th percentile
(rounded up to 0.1), steps of 0.1. z-scores are pooled over the five signals (pelvis, four limbs) and all clips.
  ~/venvs/climbanalytics-np232/bin/python sweep.py
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

STATES = [s.value for s in sc.KNOWN_STATES]
SHORT_S = (0.1, 0.2, 0.3, 0.5)   # run-length cut points reported (not proposals)


def runs_of(states):
    out, i = [], 0
    while i < len(states):
        j = i
        while j + 1 < len(states) and states[j + 1] == states[i]:
            j += 1
        out.append((states[i], i, j))
        i = j + 1
    return out


def main():
    data = {}
    zpool = []
    for name in C.ALL:
        clip = C.load(name)
        joints = clip.joints()
        filled = oh.fill_gaps(joints)
        data[name] = (clip, filled)
        r0 = sc.classify_clip(filled, threshold_z=0.0, min_state_duration_s=None)   # z does not depend on the threshold
        for s in sc.SIGNALS:
            zpool += [z for z in r0.signals[s].z if z is not None]
    zpool = np.array(zpool)
    pct = {p: float(np.percentile(zpool, p)) for p in (1, 5, 10, 25, 50, 75, 90, 95, 99, 99.9)}
    lo, hi = math.floor(pct[25] * 10) / 10, math.ceil(pct[99] * 10) / 10
    grid = [round(lo + 0.1 * i, 1) for i in range(int(round((hi - lo) / 0.1)) + 1)]
    with open(HERE / "z_distribution.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scope", "signal", "n_z"] + [f"p{p}" for p in pct] + ["status"])
        w.writerow(["pooled", "all", len(zpool)] + [f"{v:.4f}" for v in pct.values()] + [""])
        for name, (clip, filled) in data.items():
            r0 = sc.classify_clip(filled, threshold_z=0.0, min_state_duration_s=None)
            for s in sc.SIGNALS:
                z = np.array([v for v in r0.signals[s].z if v is not None])
                w.writerow([name if name.startswith("IMG") else name, s, len(z)] + [f"{np.percentile(z, p):.4f}" for p in pct] + [r0.signals[s].status])
    print("grid", grid[0], grid[-1], len(grid), flush=True)

    sh_rows, du_rows, sw_rows = [], [], []
    for name, (clip, filled) in data.items():
        for T in grid:
            r = sc.classify_clip(filled, threshold_z=T, min_state_duration_s=None)
            st = r.states
            n = len(st)
            known = [s for s in st if s != "unknown"]
            row = dict(clip=name, threshold=T, n_frames=n, n_known=len(known), unknown_share=1 - len(known) / n)
            for s in STATES:
                row[f"share_{s}"] = sum(1 for x in known if x == s) / len(known) if known else np.nan
            row["pelvis_moving_share"] = (sum(1 for v in r.signals[sc.PELVIS].moving if v is True) /
                                          max(1, sum(1 for v in r.signals[sc.PELVIS].moving if v is not None)))
            row["limb_any_moving_share"] = (sum(1 for v in r.limb_any if v is True) / max(1, sum(1 for v in r.limb_any if v is not None)))
            sh_rows.append(row)
            rr = [x for x in runs_of(st) if x[0] != "unknown"]
            # switches: adjacent frame pairs, both known, different state
            sw = sum(1 for a, b in zip(st, st[1:]) if a != "unknown" and b != "unknown" and a != b)
            dur = {s: [] for s in STATES}
            for s, a, b in rr:
                dur[s].append((b - a + 1) / clip.fps)
            allr = [d for v in dur.values() for d in v]
            sw_rows.append(dict(clip=name, threshold=T, n_switches=sw, switches_per_minute=sw / (n / clip.fps / 60),
                                n_runs=len(rr), **{f"share_runs_under_{c}s": (sum(1 for d in allr if d < c) / len(allr) if allr else np.nan) for c in SHORT_S}))
            for s in STATES:
                d = np.array(dur[s])
                du_rows.append(dict(clip=name, threshold=T, state=s, n_runs=len(d),
                                    median_run_s=float(np.median(d)) if len(d) else np.nan,
                                    mean_run_s=float(d.mean()) if len(d) else np.nan, p90_run_s=float(np.percentile(d, 90)) if len(d) else np.nan,
                                    longest_run_s=float(d.max()) if len(d) else np.nan))

    def dump(rows, fn):
        with open(HERE / fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            for r in rows:
                w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})
    dump(sh_rows, "state_shares.csv"); dump(du_rows, "state_durations.csv"); dump(sw_rows, "switches.csv")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 3, figsize=(14, 7))
    for k, s in enumerate(STATES):
        a = ax.flat[k]
        for name in C.ALL:
            d = [r for r in sh_rows if r["clip"] == name]
            a.plot([r["threshold"] for r in d], [r[f"share_{s}"] for r in d], label=name, lw=1.3, ls="-" if name.startswith("IMG") else "--")
        a.set_title(f"share of known frames: {s}"); a.set_xlabel("THRESHOLD_Z")
    a = ax.flat[4]
    for name in C.ALL:
        d = [r for r in sw_rows if r["clip"] == name]
        a.plot([r["threshold"] for r in d], [r["switches_per_minute"] for r in d], label=name, lw=1.3, ls="-" if name.startswith("IMG") else "--")
    a.set_title("state switches per minute"); a.set_xlabel("THRESHOLD_Z")
    a = ax.flat[5]
    for name in C.ALL:
        d = [r for r in sh_rows if r["clip"] == name]
        a.plot([r["threshold"] for r in d], [r["unknown_share"] for r in d], label=name, lw=1.3, ls="-" if name.startswith("IMG") else "--")
    a.set_title("unknown share of frames"); a.set_xlabel("THRESHOLD_Z"); a.legend(fontsize=7)
    (HERE / "plots").mkdir(exist_ok=True)
    fig.tight_layout(); fig.savefig(HERE / "plots" / "sweep.png", dpi=120)
    print("done", flush=True)


if __name__ == "__main__":
    main()
