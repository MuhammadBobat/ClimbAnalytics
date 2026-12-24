"""
Step 6.4 (exploratory): effect of switching the trunk mirror OFF by default (D-051) on the real clips.
Five own clips (whole) and the two Ego-Exo4D cam03 takes (E1 window; aggregates only, take_1 / take_2), E1 keypoints (frozen pipeline: D-050 boxes + ViTPose-L).
For each clip: fill_gaps with tier2_mirror=True (the old default) and with the new default; report trunk gap events, joint-frames whose filled position
changed, and the change in the working CoM, pelvis speed and four-state labels (z = 0.5 and 1.0, arbitrary reference values, not proposals).
  ~/venvs/climbanalytics-np232/bin/python rerun.py
"""
from __future__ import annotations
import csv, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

TRUNK = ("left_shoulder", "right_shoulder", "left_hip", "right_hip")
ZS = (0.5, 1.0)


def down(filled, raw):
    js = oh.as_joint_series(filled, raw)
    com = metrics.compute_com_working(js, "male")
    cp = np.array([p if p is not None else (np.nan, np.nan) for p in com.positions], float)
    st, pel = {}, None
    for z in ZS:
        r = sc.classify_clip(filled, threshold_z=z, min_state_duration_s=None)
        st[z] = [s.value for s in r.states]
        if pel is None:
            pel = np.array([v if v is not None else np.nan for v in r.signals[sc.PELVIS].velocity], float)
    return cp, pel, st


def main():
    rows = []
    for name in C.ALL:
        clip = C.load(name)
        raw = clip.joints()
        old = oh.fill_gaps(raw, oh.OcclusionParams(tier2_mirror=True))
        new = oh.fill_gaps(raw)
        assert oh.OcclusionParams().tier2_mirror is False
        ev = [e for n in TRUNK for e in new[n].events]
        ev_old = [e for n in TRUNK for e in old[n].events]
        n_mirror_old = sum(1 for e in ev_old if e.method == "mirror")
        changed = 0
        changed_frames = set()
        for n in old:
            for t, (a, b) in enumerate(zip(old[n].positions, new[n].positions)):
                if a != b:
                    changed += 1
                    changed_frames.add(t)
        flags_equal = all(old[n].flags == new[n].flags for n in old)
        r = dict(clip=name, n_frames=clip.n, trunk_gap_events=len(ev), trunk_gap_frames=sum(e.length for e in ev),
                 trunk_gap_events_filled_by_mirror_in_old_default=n_mirror_old,
                 trunk_gap_max_len=max([e.length for e in ev], default=0), joint_frames_changed=changed, frames_changed=len(changed_frames),
                 flags_identical=flags_equal)
        co, po, so = down(old, raw)
        cn, pn, sn = down(new, raw)
        tor = clip.torso
        dcom = np.hypot(*(co - cn).T) / tor
        r["com_change_max_torso"] = float(np.nanmax(dcom)) if np.isfinite(dcom).any() else 0.0
        r["com_change_median_over_changed_frames_torso"] = float(np.nanmedian(dcom[list(changed_frames)])) if changed_frames else 0.0
        dp = np.abs(po - pn) / tor            # compute_velocity is in px per second already
        r["pelvis_speed_change_max_torso_per_s"] = float(np.nanmax(dp)) if np.isfinite(dp).any() else 0.0
        r["pelvis_speed_n_steps_changed"] = int(np.sum(dp > 0))
        r["pelvis_speed_change_median_over_changed_steps_torso_per_s"] = float(np.nanmedian(dp[dp > 0])) if np.any(dp > 0) else 0.0
        for z in ZS:
            r[f"labels_changed_z{z}"] = sum(1 for a, b in zip(so[z], sn[z]) if a != b)
        rows.append(r)
    with open(HERE / "mirror_off_rerun.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(open(HERE / "mirror_off_rerun.csv").read())


if __name__ == "__main__":
    main()
