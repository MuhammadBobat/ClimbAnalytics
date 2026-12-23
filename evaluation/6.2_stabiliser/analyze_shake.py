"""
Step 6.2 diagnostic: per-clip camera shake against the criterion of PROTOCOL.md (written before any measurement). Reads the transforms
estimated by estimate_motion.py (outside the repo) and the reference noise (reference_noise.csv). Writes shake_per_clip.csv and
criterion_per_clip.csv. Part C applies the shake-only correction (shake_lib.correction_matrices, full=False) to the keypoints and re-runs the
working CoM, pelvis speed and the four-state classifier (z=1.0, no smoothing; arbitrary reference value) on corrected against uncorrected.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import shake_lib as S  # noqa: E402
import state_classifier as sc  # noqa: E402
from estimate_motion import OUT as SHAKE  # noqa: E402

Z_REF = 1.0


def rms(v):
    return float(np.sqrt(np.mean(np.square(v))))


def pipeline(joints, fps):
    filled = oh.fill_gaps(joints)
    com = metrics.compute_com_working(oh.as_joint_series(filled, joints), "male")
    xy = np.array([p if p is not None else (np.nan, np.nan) for p in com.positions], float)
    r = sc.classify_clip(filled, threshold_z=Z_REF, min_state_duration_s=None)
    pel = np.array([v if v is not None else np.nan for v in r.signals[sc.PELVIS].velocity], float)
    return xy, pel, np.array([s.value for s in r.states])


def corrected_joints(clip, K):
    out = {}
    for j in C.COCO:
        o = clip.observed(j)
        pts = S.apply_points(K, clip.pos[j])
        pos = [(float(pts[t, 0]), float(pts[t, 1])) if o[t] else None for t in range(clip.n)]
        js = clip.joints()[j]
        out[j] = metrics.JointSeries(j, pos, js.timestamps, js.gap_reasons, js.confidences)
    return out


def main():
    ref = {r["clip"]: r for r in csv.DictReader(open(HERE / "reference_noise.csv"))}
    rows, crit = [], []
    for name in C.ALL:
        clip = C.load(name)
        z = np.load(SHAKE / f"{name}.npz")
        n, fps = clip.n, float(z["fps"])
        W = S.window_frames(fps)
        Cs = [S.cumulative(z["M"][k], z["ok"]) for k in range(3)]
        hips = (clip.pos["left_hip"] + clip.pos["right_hip"]) / 2
        q = np.nanmedian(hips, axis=0)
        torso = clip.torso
        d = [S.camera_displacement(c, q) for c in Cs]
        hp = [S.highpass(x, W) for x in d]
        dd = [np.diff(x, 2, axis=0) / np.sqrt(6) for x in d]
        A_val = max(rms(hp[0][:, 0]), rms(hp[0][:, 1])) / torso
        A_floor = max(rms((hp[1] - hp[2])[:, 0]), rms((hp[1] - hp[2])[:, 1])) / np.sqrt(2) / torso
        B_val = max(rms(dd[0][:, 0]), rms(dd[0][:, 1])) / torso
        B_floor = max(rms((dd[1] - dd[2])[:, 0]), rms((dd[1] - dd[2])[:, 1])) / np.sqrt(2) / torso
        mag = np.hypot(*hp[0].T) / torso
        tx, ty, ang, ls = S.decompose(Cs[0])
        ang_hp = S.highpass(ang, W); ls_hp = S.highpass(ls, W)
        low = d[0] - hp[0]
        rows.append(dict(clip=name, n_frames=n, valid_pair_share=float(z["ok"][1:].mean()), median_inliers=float(np.median(z["inliers"][z["ok"]])),
                         torso_px=torso, hp_rms_x_px=rms(hp[0][:, 0]), hp_rms_y_px=rms(hp[0][:, 1]), hp_p95_mag_px=float(np.percentile(mag * torso, 95)),
                         hp_rms_torso=A_val, hp_p95_torso=float(np.percentile(mag, 95)), hp_floor_torso=A_floor,
                         d2_rms_torso=B_val, d2_floor_torso=B_floor,
                         rot_hp_rms_deg=float(np.degrees(rms(ang_hp))), scale_hp_rms_pct=100 * rms(ls_hp),
                         lowpass_range_px=float(np.max(np.hypot(*(low - low[0]).T))), total_drift_px=float(np.hypot(*(d[0][-1] - d[0][0])))))
        # criterion C: shake-only correction applied to keypoints
        K = S.correction_matrices(Cs[0], W, full=False)
        j0 = clip.joints()
        xy0, pel0, st0 = pipeline(j0, fps)
        xy1, pel1, st1 = pipeline(corrected_joints(clip, K), fps)
        dcom = np.hypot(*(xy1 - xy0).T) / torso
        dcom = dcom[~np.isnan(dcom)]
        dpel = np.abs(pel1 - pel0) / torso
        dpel = dpel[~np.isnan(dpel)]
        kn = (st0 != "unknown") & (st1 != "unknown")
        change = float(np.mean(st0[kn] != st1[kn]))
        rf = ref[name]
        rsd, d2s = float(rf["resid_sd_torso_used"]), float(rf["d2_sigma_torso_used"])
        A = A_val >= 0.5 * rsd and A_val > A_floor
        B = B_val >= 0.5 * d2s and B_val > B_floor
        Ci = float(np.median(dcom)) >= 0.5 * rsd
        Cii = change > 0.01
        Ciii = float(np.median(dpel)) >= 0.5 * d2s * fps
        crit.append(dict(clip=name, ref_source=rf["source_used"], resid_sd_torso=rsd, d2_sigma_torso=d2s,
                         A_value=A_val, A_threshold=0.5 * rsd, A_floor=A_floor, A_met=A,
                         B_value=B_val, B_threshold=0.5 * d2s, B_floor=B_floor, B_met=B,
                         C_com_median_change_torso=float(np.median(dcom)), C_com_threshold=0.5 * rsd, C_com_met=Ci,
                         C_label_change_share=change, C_label_met=Cii,
                         C_pelvis_speed_median_change=float(np.median(dpel)), C_pelvis_speed_threshold=0.5 * d2s * fps, C_pelvis_met=Ciii,
                         NEEDED=bool(A or B or Ci or Cii or Ciii)))
        print(name, "needed" if crit[-1]["NEEDED"] else "not needed", flush=True)

    def dump(rs, fn):
        with open(HERE / fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0]), lineterminator="\n"); w.writeheader()
            for r in rs:
                w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})
    dump(rows, "shake_per_clip.csv"); dump(crit, "criterion_per_clip.csv")


if __name__ == "__main__":
    main()
