"""
Aggregate the shards written by run_trials.py (outside the repo) into CSVs and tables.md in this folder. No per-frame data is written here:
only aggregates (counts, medians, percentiles). Own clips and the two takes are pooled as 'own' and 'takes' and also shown per clip.
  ~/venvs/climbanalytics-np232/bin/python analyze.py
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clips as C  # noqa: E402
import run_trials as R  # noqa: E402

SH = R.OUT
LIMB = {"left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_knee", "right_knee", "left_ankle", "right_ankle"}
TRUNK = {"left_shoulder", "right_shoulder", "left_hip", "right_hip"}
BUCKET = [(1, 4, "1-4"), (5, 10, "5-10"), (15, 20, "15-20"), (25, 40, "25-40")]


def bucket(L):
    for a, b, n in BUCKET:
        if a <= L <= b:
            return n


def cond_class(c):
    if c in LIMB:
        return "single_limb"
    if c in TRUNK:
        return "single_trunk"
    return "group_" + c


def q(x, p):
    x = x[~np.isnan(x)]
    return float(np.percentile(x, p)) if len(x) else np.nan


def summarise(df, by):
    g = df.groupby(by, dropna=False)
    rows = []
    for k, d in g:
        k = k if isinstance(k, tuple) else (k,)
        e = d["mean_px"].to_numpy(float)
        et = d["mean_torso"].to_numpy(float)
        rows.append({**dict(zip(by, k)), "n_spans_joints": len(d), "n_unavailable": int(np.isnan(e).sum()),
                     "median_px": q(e, 50), "p90_px": q(e, 90), "mean_px": float(np.nanmean(e)) if (~np.isnan(e)).any() else np.nan,
                     "median_torso": q(et, 50), "p90_torso": q(et, 90), "mean_torso": float(np.nanmean(et)) if (~np.isnan(et)).any() else np.nan})
    return pd.DataFrame(rows)


def md(df, floatfmt=3):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(("" if (isinstance(v, float) and np.isnan(v)) else (f"{v:.{floatfmt}f}" if isinstance(v, float) else str(v))) for v in r) + " |")
    return "\n".join(out)


def main():
    rows, ds = [], []
    for p in sorted(SH.glob("*.pkl")):
        d = pickle.load(open(p, "rb"))
        rows += d["rows"]
        ds += d["ds"]
    for p in sorted((SH.parent / "shards_nomirror").glob("*.pkl")):      # extra run: only the method kalman_nomirror is taken from it
        d = pickle.load(open(p, "rb"))
        rows += [r for r in d["rows"] if r["method"] == "kalman_nomirror"]
        ds += [r for r in d["ds"] if r["method"] == "kalman_nomirror"]
    df = pd.DataFrame(rows)
    df["clip_pub"] = df["clip"]
    df["source"] = np.where(df["clip"].str.startswith("IMG"), "own", "takes")
    df["mean_torso"] = df["mean_px"] / df["torso"]
    df["max_torso"] = df["max_px"] / df["torso"]
    df["cclass"] = df["cond"].map(cond_class)
    df["bucket"] = df["L"].map(bucket)
    sp = df[df.method == "d030"]
    ps_cuts = np.nanpercentile(sp["pelvis_speed"], [100 / 3, 200 / 3])
    js_cuts = np.nanpercentile(sp["joint_speed"], [100 / 3, 200 / 3])
    lab = np.array(["slow", "medium", "fast"])
    df["pelvis_speed_bin"] = lab[np.digitize(df["pelvis_speed"], ps_cuts)]
    df["joint_speed_bin"] = lab[np.digitize(df["joint_speed"], js_cuts)]
    out = {}
    meta = pd.DataFrame([dict(item="pelvis_speed_tercile_cuts_torso_per_s", v1=ps_cuts[0], v2=ps_cuts[1]),
                         dict(item="joint_speed_tercile_cuts_torso_per_s", v1=js_cuts[0], v2=js_cuts[1])])
    meta.to_csv(HERE / "speed_cutpoints.csv", index=False)
    cnt = (sp.groupby(["source", "clip", "cclass"]).size().unstack(fill_value=0)).reset_index()
    cnt.to_csv(HERE / "trial_counts_by_clip.csv", index=False)
    cnt2 = sp.groupby(["L", "cclass"]).size().unstack(fill_value=0).reset_index()
    cnt2.to_csv(HERE / "trial_counts_by_length.csv", index=False)

    single = df[df.cclass.isin(["single_limb", "single_trunk"])]
    out["by_length"] = summarise(single, ["cclass", "L", "method"]); out["by_length"].to_csv(HERE / "error_by_length.csv", index=False)
    out["by_bucket"] = summarise(single, ["cclass", "bucket", "method"]); out["by_bucket"].to_csv(HERE / "error_by_bucket.csv", index=False)
    out["by_joint"] = summarise(single, ["cond", "bucket", "method"]); out["by_joint"].to_csv(HERE / "error_by_joint.csv", index=False)
    out["by_speed"] = summarise(single, ["cclass", "pelvis_speed_bin", "bucket", "method"]); out["by_speed"].to_csv(HERE / "error_by_pelvis_speed.csv", index=False)
    out["by_jspeed"] = summarise(single, ["cclass", "joint_speed_bin", "bucket", "method"]); out["by_jspeed"].to_csv(HERE / "error_by_joint_speed.csv", index=False)
    out["by_group"] = summarise(df[df.cclass.str.startswith("group")], ["cond", "bucket", "method"]); out["by_group"].to_csv(HERE / "error_by_group.csv", index=False)
    out["by_clip"] = summarise(single, ["source", "clip", "bucket", "method"]); out["by_clip"].to_csv(HERE / "error_by_clip.csv", index=False)
    out["by_source"] = summarise(single, ["source", "cclass", "bucket", "method"]); out["by_source"].to_csv(HERE / "error_by_source.csv", index=False)

    # paired differences against linear and hold (same span, same joint); d030 rows with a position only
    key = ["clip", "cond", "joint", "L", "rep", "start"]
    w = df.pivot_table(index=key, columns="method", values="mean_torso", aggfunc="first").reset_index()
    wp = df.pivot_table(index=key, columns="method", values="mean_px", aggfunc="first").reset_index()
    w["cclass"] = w["cond"].map(cond_class); w["bucket"] = w["L"].map(bucket)
    wp["cclass"] = w["cclass"]; wp["bucket"] = w["bucket"]
    prow = []
    for (cc, L), d in w[w.cclass.isin(["single_limb", "single_trunk"])].groupby(["cclass", "L"]):
        dp = wp.loc[d.index]
        for other in ("linear", "hold", "kalman_any", "d030"):
            for m in ("d030", "kalman_any", "kalman_nomirror"):
                if m == other or m not in d.columns or other not in d.columns:
                    continue
                a, b = d[m], d[other]
                ok = a.notna() & b.notna()
                if not ok.any():
                    continue
                diff = (a - b)[ok]
                diffp = (dp[m] - dp[other])[ok]
                prow.append(dict(cclass=cc, L=L, method=m, vs=other, n=int(ok.sum()), median_diff_torso=float(diff.median()),
                                 median_diff_px=float(diffp.median()), share_method_better=float((diff < 0).mean())))
    out["paired"] = pd.DataFrame(prow); out["paired"].to_csv(HERE / "paired_differences.csv", index=False)

    # availability of d030 by length (share of hidden spans that received a position)
    d0 = df[df.method == "d030"].copy()
    d0["has_pos"] = (d0.n_avail == d0.L).astype(float)
    av = d0.groupby(["cclass", "L"]).agg(n=("has_pos", "size"), share_with_position=("has_pos", "mean")).reset_index()
    av.to_csv(HERE / "d030_availability.csv", index=False); out["avail"] = av

    # downstream
    dd = pd.DataFrame([{k: v for k, v in r.items() if not isinstance(v, np.ndarray)} for r in ds])
    dd["cclass"] = dd["cond"].map(cond_class)
    arr = {"com": [r["com_err_torso"] for r in ds], "pel": [r["pel_abs_diff_torso_per_s"] for r in ds]}
    drows = []
    for (cc, L, m), idx in dd.groupby(["cclass", "L", "method"]).groups.items():
        sub = dd.loc[idx]
        com = np.concatenate([arr["com"][i] for i in idx]); pel = np.concatenate([arr["pel"][i] for i in idx])
        r = dict(cclass=cc, L=L, method=m, n_scenarios=len(sub), n_hidden_frames=int(sub.n_hidden.sum()),
                 com_share_defined=sub.com_avail.sum() / max(sub.com_avail_ref.sum(), 1),
                 com_err_median_torso=q(com, 50), com_err_p95_torso=q(com, 95), com_err_max_torso=float(np.nanmax(com)) if (~np.isnan(com)).any() else np.nan,
                 pel_share_defined=sub.pel_avail.sum() / max(sub.pel_avail_ref.sum(), 1),
                 pel_speed_diff_median_torso_per_s=q(pel, 50), pel_speed_diff_p95_torso_per_s=q(pel, 95))
        for z in R.THRESHOLDS:
            bk, fl = sub[f"z{z}_aff_both_known"].sum(), sub[f"z{z}_aff_flip"].sum()
            k2u = sub[f"z{z}_aff_known_to_unknown"].sum()
            r[f"z{z}_aff_flip_rate"] = fl / bk if bk else np.nan
            r[f"z{z}_aff_known_to_unknown_rate"] = k2u / (bk + k2u) if (bk + k2u) else np.nan
            r[f"z{z}_clip_flip_per_1000_frames"] = 1000 * sub[f"z{z}_all_flip"].sum() / sub.n_frames.sum()
        drows.append(r)
    out["down"] = pd.DataFrame(drows).sort_values(["cclass", "L", "method"]); out["down"].to_csv(HERE / "downstream_by_length.csv", index=False)
    # downstream by bucket
    brows = []
    dd["bucket"] = dd["L"].map(bucket)
    for (cc, bk_, m), idx in dd.groupby(["cclass", "bucket", "method"]).groups.items():
        sub = dd.loc[idx]
        com = np.concatenate([arr["com"][i] for i in idx]); pel = np.concatenate([arr["pel"][i] for i in idx])
        r = dict(cclass=cc, bucket=bk_, method=m, n_scenarios=len(sub), com_share_defined=sub.com_avail.sum() / max(sub.com_avail_ref.sum(), 1),
                 com_err_median_torso=q(com, 50), com_err_p95_torso=q(com, 95),
                 pel_speed_diff_median_torso_per_s=q(pel, 50), pel_speed_diff_p95_torso_per_s=q(pel, 95))
        for z in R.THRESHOLDS:
            bk, fl = sub[f"z{z}_aff_both_known"].sum(), sub[f"z{z}_aff_flip"].sum()
            k2u = sub[f"z{z}_aff_known_to_unknown"].sum()
            r[f"z{z}_aff_flip_rate"] = fl / bk if bk else np.nan
            r[f"z{z}_aff_known_to_unknown_rate"] = k2u / (bk + k2u) if (bk + k2u) else np.nan
        brows.append(r)
    out["down_b"] = pd.DataFrame(brows); out["down_b"].to_csv(HERE / "downstream_by_bucket.csv", index=False)

    # reference scale: pose noise from 5.1a
    noise = pd.read_csv(HERE.parent / "5.1a/noise_estimates.csv")[["clip", "resid_sd_torso", "d2_sigma_torso"]]
    noise.to_csv(HERE / "reference_noise_5.1a.csv", index=False)

    # tables.md
    T = []
    T.append("## Trials (spans x joints, per method; d030 rows shown)\n\n" + md(cnt2))
    T.append("\n## Clips\n\n" + md(cnt))
    t = out["by_length"][out["by_length"].method.isin(["d030", "kalman_any", "kalman_nomirror", "linear", "hold"])]
    for cc in ("single_limb", "single_trunk"):
        tt = t[t.cclass == cc].pivot_table(index="L", columns="method", values="median_torso").reset_index()
        pp = t[t.cclass == cc].pivot_table(index="L", columns="method", values="median_px").reset_index()
        p9 = t[t.cclass == cc].pivot_table(index="L", columns="method", values="p90_torso").reset_index()
        T.append(f"\n## Median error in torso lengths by gap length, {cc}\n\n" + md(tt, 4))
        T.append(f"\n## Median error in px, {cc}\n\n" + md(pp, 2))
        T.append(f"\n## 90th percentile error in torso lengths, {cc}\n\n" + md(p9, 4))
    T.append("\n## d030 availability (share of hidden spans that got a position)\n\n" + md(av.pivot_table(index="L", columns="cclass", values="share_with_position").reset_index(), 3))
    T.append("\n## Paired differences (method minus vs; negative = method closer), limb joints\n\n" + md(out["paired"][out["paired"].cclass == "single_limb"], 4))
    T.append("\n## Paired differences, trunk joints\n\n" + md(out["paired"][out["paired"].cclass == "single_trunk"], 4))
    T.append("\n## Error by joint, bucket, method (median px / median torso / n)\n\n" + md(out["by_joint"][["cond", "bucket", "method", "n_spans_joints", "n_unavailable", "median_px", "median_torso", "p90_torso"]], 4))
    T.append("\n## Error by pelvis speed tercile (single joints, median torso)\n\n" + md(out["by_speed"][["cclass", "pelvis_speed_bin", "bucket", "method", "n_spans_joints", "median_torso", "p90_torso"]], 4))
    T.append("\n## Error by the joint's own speed tercile (single joints, median torso)\n\n" + md(out["by_jspeed"][["cclass", "joint_speed_bin", "bucket", "method", "n_spans_joints", "median_torso", "p90_torso"]], 4))
    T.append("\n## Joint groups (median torso, p90)\n\n" + md(out["by_group"][["cond", "bucket", "method", "n_spans_joints", "n_unavailable", "median_px", "median_torso", "p90_torso"]], 4))
    T.append("\n## Own clips against takes (single joints)\n\n" + md(out["by_source"][["source", "cclass", "bucket", "method", "n_spans_joints", "median_px", "median_torso", "p90_torso"]], 4))
    T.append("\n## Per clip (single joints)\n\n" + md(out["by_clip"][["clip", "bucket", "method", "n_spans_joints", "median_px", "median_torso"]], 4))
    T.append("\n## Reference noise scales, 5.1a (own clips; torso lengths)\n\n" + md(noise, 4))
    T.append("\n## Downstream by gap-length bucket\n\n" + md(out["down_b"], 4))
    T.append("\n## Downstream by gap length\n\n" + md(out["down"][["cclass", "L", "method", "n_scenarios", "com_share_defined", "com_err_median_torso", "com_err_p95_torso", "pel_share_defined", "pel_speed_diff_median_torso_per_s", "pel_speed_diff_p95_torso_per_s"]], 4))
    T.append("\n## Label flips by gap length\n\n" + md(out["down"][["cclass", "L", "method", "z0.5_aff_flip_rate", "z0.5_aff_known_to_unknown_rate", "z0.5_clip_flip_per_1000_frames", "z1.0_aff_flip_rate", "z1.0_aff_known_to_unknown_rate", "z1.0_clip_flip_per_1000_frames"]], 4))
    (HERE / "tables.md").write_text("# Tables (generated by analyze.py)\n\n" + "\n".join(T) + "\n")

    # figures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for a, cc in zip(ax, ("single_limb", "single_trunk")):
        for m, col in zip(("d030", "kalman_any", "kalman_nomirror", "linear", "hold"), ("#1f77b4", "#2ca02c", "#d62728", "#ff7f0e", "#7f7f7f")):
            d = out["by_length"][(out["by_length"].cclass == cc) & (out["by_length"].method == m)].dropna(subset=["median_torso"])
            a.plot(d.L, d.median_torso, marker="o", label=m, color=col)
        a.axvline(20, color="k", ls=":")
        a.set_title(cc); a.set_xlabel("gap length (frames)"); a.set_yscale("log")
    ax[0].set_ylabel("median error (torso lengths)"); ax[0].legend()
    (HERE / "plots").mkdir(exist_ok=True)
    fig.tight_layout(); fig.savefig(HERE / "plots" / "error_vs_length.png", dpi=130)
    print("wrote tables.md and CSVs")


if __name__ == "__main__":
    main()
