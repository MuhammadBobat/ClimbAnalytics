"""
Occlusion evaluation, D-030 artificial-gap validation (exploratory, post hoc, not pre-registered; rule fixed in PROTOCOL.md).
Hides clearly-detected stretches of one joint or a joint group, fills them with the production D-030 rule (occlusion_handling.fill_gaps,
default parameters) and with baselines, and measures (a) error against the original keypoint, (b) the effect on the working CoM,
pelvis speed and the four-state labels. Resumable: one shard per (clip, condition) in ~/lab22-data/exp/occl/shards (outside the repo).

  ~/venvs/climbanalytics-np232/bin/python run_trials.py [--workers 5] [--only CLIP]
"""
from __future__ import annotations

import argparse
import math
import os
import pickle
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clips as C  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

SEED = 20261223
LENGTHS = [1, 2, 3, 4, 5, 7, 10, 15, 20, 25, 30, 40]
REPS = 3                 # independent random draws of non-overlapping spans per (clip, condition, length)
CTX = 10                 # observed frames required on each side of a hidden span (the Kalman window, tier2_context)
SEP = 20                 # observed frames kept between two hidden spans of one draw
CAP = 60                 # max spans per draw
CLEAR = 0.7              # "clearly detected": confidence at or above this on every hidden frame (context: the usual 0.5 line)
THRESHOLDS = (0.5, 1.0)  # z thresholds used only to count label flips (NOT a proposal; see task 2)
SEX = "male"
METHODS = ["d030", "kalman_any", "linear", "hold"]
OUT = Path.home() / ("lab22-data/exp/occl/shards_nomirror" if os.environ.get("OCCL_EXTRA") == "nomirror" else "lab22-data/exp/occl/shards")
EXTRA = os.environ.get("OCCL_EXTRA") == "nomirror"   # env OCCL_EXTRA=nomirror (read in every worker): only the trunk-related conditions, adding method kalman_nomirror (OcclusionParams.tier2_mirror=False)
TRUNK_CONDS = ("left_shoulder", "right_shoulder", "left_hip", "right_hip", "hips", "shoulders")

CONDITIONS = {j: (j,) for j in C.BODY12}
CONDITIONS.update({
    "hips": ("left_hip", "right_hip"), "shoulders": ("left_shoulder", "right_shoulder"),
    "wrists": ("left_wrist", "right_wrist"), "ankles": ("left_ankle", "right_ankle"),
    "trunk4": ("left_shoulder", "right_shoulder", "left_hip", "right_hip"),
})


def valid_starts(clip: C.Clip, joints: tuple, L: int) -> np.ndarray:
    n = clip.n
    obs = np.ones(n, bool)
    clr = np.ones(n, bool)
    for j in joints:
        o = clip.observed(j)
        obs &= o
        clr &= o & (clip.conf[j] >= CLEAR)
    co, cc = np.concatenate([[0], np.cumsum(obs)]), np.concatenate([[0], np.cumsum(clr)])
    s = np.arange(CTX, n - L - CTX + 1)
    ok_ctx = (co[s + L + CTX] - co[s - CTX]) == L + 2 * CTX
    ok_clr = (cc[s + L] - cc[s]) == L
    return s[ok_ctx & ok_clr]


def choose_spans(starts: np.ndarray, L: int, rng) -> list[int]:
    blocked = set()
    out = []
    for s in rng.permutation(starts):
        s = int(s)
        if s in blocked:
            continue
        out.append(s)
        blocked.update(range(s - L - SEP, s + L + SEP + 1))
        if len(out) >= CAP:
            break
    return sorted(out)


def hide(joints: dict, names: tuple, spans: list[int], L: int) -> dict:
    out = dict(joints)
    for nme in names:
        js = joints[nme]
        pos, rs, cf = list(js.positions), list(js.gap_reasons), list(js.confidences)
        for s in spans:
            for t in range(s, s + L):
                pos[t], rs[t], cf[t] = None, metrics.GAP_MISSING_DETECTION, None
        out[nme] = metrics.JointSeries(nme, pos, js.timestamps, rs, cf)
    return out


def baseline_fill(orig_xy: np.ndarray, s: int, L: int, kind: str) -> np.ndarray:
    a, b = orig_xy[s - 1], orig_xy[s + L]
    if kind == "hold":
        return np.repeat(a[None], L, axis=0)
    w = (np.arange(1, L + 1) / (L + 1))[:, None]
    return a[None] + w * (b - a)[None]


def make_filled(base: dict, names: tuple, spans, L, clip, kind: str) -> dict:
    """FilledJoint dict where the hidden spans carry a baseline fill (flag tier2); everything else as in `base`."""
    out = dict(base)
    for nme in names:
        f = base[nme]
        pos, fl = list(f.positions), list(f.flags)
        for s in spans:
            fill = baseline_fill(clip.pos[nme], s, L, kind)
            for k in range(L):
                pos[s + k] = (float(fill[k, 0]), float(fill[k, 1]))
                fl[s + k] = oh.Flag.TIER2
        out[nme] = replace(f, positions=pos, flags=fl)
    return out


def relabel_usable(filled: dict) -> dict:
    """force_method='kalman' keeps the length-based flag (tier3 over 20 frames) although it gives a position; for the
    'what if the cut were longer' arm, a frame with a Kalman position counts as usable (tier2)."""
    return {n: replace(f, flags=[oh.Flag.TIER2 if (p is not None and fl == oh.Flag.TIER3) else fl
                                 for p, fl in zip(f.positions, f.flags)]) for n, f in filled.items()}


def downstream(filled: dict, raw_joints: dict):
    """CoM positions (n,2) NaN where None, pelvis speed (n,) NaN, states per threshold (list of str)."""
    js = oh.as_joint_series(filled, raw_joints)
    com = metrics.compute_com_working(js, SEX)
    cp = np.array([p if p is not None else (np.nan, np.nan) for p in com.positions], float)
    states, pel = {}, None
    for z in THRESHOLDS:
        r = sc.classify_clip(filled, threshold_z=z, min_state_duration_s=None)
        states[z] = [s.value for s in r.states]
        if pel is None:
            pel = np.array([v if v is not None else np.nan for v in r.signals[sc.PELVIS].velocity], float)
    return cp, pel, states


def run_task(args):
    name, cond = args
    shard = OUT / f"{name}__{cond}.pkl"
    if shard.exists():
        return name, cond, "cached", 0.0
    t0 = time.time()
    clip = C.load(name)
    torso = clip.torso
    joints = clip.joints()
    ref_f = oh.fill_gaps(joints)                       # reference: the original clip, natural gaps filled by D-030
    ref_com, ref_pel, ref_st = downstream(ref_f, joints)
    names = CONDITIONS[cond]
    cidx = list(CONDITIONS).index(cond)
    nidx = C.ALL.index(name)
    rows, ds_rows = [], []
    for li, L in enumerate(LENGTHS):
        starts = valid_starts(clip, names, L)
        for rep in range(REPS):
            if len(starts) == 0:
                continue
            rng = np.random.default_rng([SEED, nidx, cidx, li, rep])
            spans = choose_spans(starts, L, rng)
            hid = hide(joints, names, spans, L)
            fills = {"d030": oh.fill_gaps(hid)}
            if EXTRA:
                fills["kalman_nomirror"] = oh.fill_gaps(hid, oh.OcclusionParams(tier2_mirror=False))
            else:
                fills["kalman_any"] = (fills["d030"] if L <= oh.TIER2_MAX_FRAMES
                                       else relabel_usable(oh.fill_gaps(hid, oh.OcclusionParams(force_method="kalman"))))
            methods = list(fills) + ["linear", "hold"]
            fills["linear"] = make_filled(fills["d030"], names, spans, L, clip, "linear")
            fills["hold"] = make_filled(fills["d030"], names, spans, L, clip, "hold")
            hidden_frames = np.array([s + k for s in spans for k in range(L)])
            aff = np.unique(np.concatenate([hidden_frames, [s + L for s in spans]]))      # frames whose velocity/state uses a hidden frame
            # trial rows: one per span x joint x method
            for s in spans:
                for nme in names:
                    truth = clip.pos[nme][s:s + L]
                    sp_j = float(np.nanmean(np.hypot(*np.diff(clip.pos[nme][s - 1:s + L + 1], axis=0).T))) * clip.fps / torso
                    hm = (clip.pos["left_hip"][s - 1:s + L + 1] + clip.pos["right_hip"][s - 1:s + L + 1]) / 2
                    sp_p = float(np.mean(np.hypot(*np.diff(hm, axis=0).T))) * clip.fps / torso if not np.isnan(hm).any() else np.nan
                    for m in methods:
                        f = fills[m][nme]
                        est = np.array([f.positions[s + k] if (f.positions[s + k] is not None and f.flags[s + k] in oh.USABLE_FLAGS)
                                        else (np.nan, np.nan) for k in range(L)], float)
                        err = np.hypot(*(est - truth).T)
                        rows.append(dict(clip=name, cond=cond, joint=nme, L=L, rep=rep, start=s, method=m,
                                         n_avail=int((~np.isnan(err)).sum()),
                                         mean_px=float(np.nanmean(err)) if (~np.isnan(err)).any() else np.nan,
                                         max_px=float(np.nanmax(err)) if (~np.isnan(err)).any() else np.nan,
                                         last_px=float(err[-1]), mid_px=float(err[L // 2]),
                                         torso=torso, pelvis_speed=sp_p, joint_speed=sp_j))
            # downstream, one row per method
            for m in methods:
                if m == "kalman_any" and L <= oh.TIER2_MAX_FRAMES:
                    continue
                cp, pel, st = downstream(fills[m], hid)
                dcom = np.hypot(*(cp[hidden_frames] - ref_com[hidden_frames]).T) / torso
                dpel = np.abs(pel[aff] - ref_pel[aff]) / torso
                rec = dict(clip=name, cond=cond, L=L, rep=rep, method=m, n_spans=len(spans), n_hidden=len(hidden_frames),
                           n_aff=len(aff), com_err_torso=dcom, com_avail_ref=int((~np.isnan(ref_com[hidden_frames, 0])).sum()),
                           com_avail=int((~np.isnan(cp[hidden_frames, 0])).sum()),
                           pel_abs_diff_torso_per_s=dpel, pel_avail_ref=int((~np.isnan(ref_pel[aff])).sum()),
                           pel_avail=int((~np.isnan(pel[aff])).sum()), n_frames=clip.n)
                for z in THRESHOLDS:
                    a, b = np.array(ref_st[z]), np.array(st[z])
                    ka, kb = a != "unknown", b != "unknown"
                    aa, bb, kaa, kbb = a[aff], b[aff], ka[aff], kb[aff]
                    rec[f"z{z}_aff_both_known"] = int((kaa & kbb).sum())
                    rec[f"z{z}_aff_flip"] = int((kaa & kbb & (aa != bb)).sum())
                    rec[f"z{z}_aff_known_to_unknown"] = int((kaa & ~kbb).sum())
                    rec[f"z{z}_aff_unknown_to_known"] = int((~kaa & kbb).sum())
                    rec[f"z{z}_all_both_known"] = int((ka & kb).sum())
                    rec[f"z{z}_all_flip"] = int((ka & kb & (a != b)).sum())
                    rec[f"z{z}_all_known_to_unknown"] = int((ka & ~kb).sum())
                ds_rows.append(rec)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = shard.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(dict(rows=rows, ds=ds_rows, torso=torso, fps=clip.fps, n=clip.n), f)
    tmp.rename(shard)
    return name, cond, "done", time.time() - t0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--only", default=None)
    ap.add_argument("--conds", default=None)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    clips_ = [a.only] if a.only else C.ALL
    conds = a.conds.split(",") if a.conds else (list(TRUNK_CONDS) if EXTRA else list(CONDITIONS))
    tasks = [(c, k) for c in clips_ for k in conds]
    print(f"{len(tasks)} tasks, workers {a.workers}", flush=True)
    t0 = time.time()
    with Pool(a.workers) as p:
        for i, (c, k, st, dt) in enumerate(p.imap_unordered(run_task, tasks), 1):
            print(f"[{i}/{len(tasks)}] {c} {k} {st} {dt:.0f}s elapsed {time.time()-t0:.0f}s", flush=True)
    print("finished", flush=True)
