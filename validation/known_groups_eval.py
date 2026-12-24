"""
Known-groups evaluation (step 4.3; ARCHITECTURE.md section 7, D-015, D-004a, D-036). NOT a pipeline module.

Per-take measures at every cell of a pre-specified grid, one value per climber (median over that climber's takes), then a
two-sided Kruskal-Wallis test across the ordered proficiency levels and a Spearman rank correlation with the level.
The result is reported for EVERY grid cell; no cell is chosen by its result (D-004a). The headline is the primary cell
fixed in validation/known_groups_config.json, which must be committed and unmodified before this script will run.

Measures per take: share of known frames with the pelvis immobile (immobility + hold interaction), share in hold
interaction (D-015, from the D-035 classifier at the cell's threshold and minimum duration); median pelvis speed in torso
lengths per second and plateau share of the clip at the plateau cell (D-036). SECONDARY, exploratory block (D-062): lateral
CoM sway in torso lengths (config "secondary_lateral_sway"), reported separately and counted among the tests.

Usage (the manifest is a private CSV OUTSIDE the repo; its ids never enter the repo):
  python validation/known_groups_eval.py --manifest ~/private/manifest.csv --out ~/private/known_groups_result.csv --usage-out ~/private/usable_takes_usage.csv
manifest columns: climber, group, keypoints_csv, first_frame, last_frame (window inclusive; blank = whole file).
Tested on synthetic data only (tests/test_known_groups.py); never run on Ego-Exo4D by this repo's tooling.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import absolute_immobility as ai  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402
import usable_takes as ut  # noqa: E402
from metrics import JointSeries  # noqa: E402

CONFIG = Path(__file__).resolve().parent / "known_groups_config.json"
SWAY_DETREND = "linear_least_squares_on_time"   # the only detrending method implemented (D-062)
SWAY_CELL = ("sway_secondary",)                  # cell key of the secondary block
LEVELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]   # ordered, D-037 label names


class NotPreregistered(RuntimeError):
    pass


def _git(repo: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def check_config(config_path: Path = CONFIG, repo: Path = REPO, primary: dict | None = None) -> dict:
    """Refuse (NotPreregistered) unless the config is tracked, committed, unmodified, and its primary cell is in its grid.
    Returns the parsed config."""
    config_path = Path(config_path).resolve()
    if not config_path.exists():
        raise NotPreregistered(f"config not found: {config_path}")
    rel = str(config_path.relative_to(Path(repo).resolve()))
    if _git(repo, "ls-files", "--error-unmatch", rel).returncode != 0:
        raise NotPreregistered("config is not tracked by git (commit it before any group result)")
    if _git(repo, "rev-parse", "--verify", "HEAD").returncode != 0 or _git(repo, "cat-file", "-e", f"HEAD:{rel}").returncode != 0:
        raise NotPreregistered("config is not in a commit")
    if _git(repo, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        raise NotPreregistered("config has uncommitted changes (a change after seeing results is not pre-registered)")
    cfg = json.loads(config_path.read_text())
    p = cfg.get("primary")
    if not p or p.get("threshold_z") is None or "min_state_duration_s" not in p:
        raise NotPreregistered("config has no primary cell")
    g = cfg["grid"]
    if p["threshold_z"] not in g["threshold_z"] or p["min_state_duration_s"] not in g["min_state_duration_s"]:
        raise NotPreregistered("primary cell is not in the grid")
    pp = cfg.get("plateau_grid", {})
    q = pp.get("primary")
    if not q or q["displacement_torso"] not in pp["displacement_torso"] or q["min_duration_s"] not in pp["min_duration_s"]:
        raise NotPreregistered("plateau primary cell missing or not in the plateau grid")
    u = cfg.get("usable_take")
    if not u or u.get("min_piece_s") is None or u.get("min_takes_per_climber") is None:
        raise NotPreregistered("config has no usable_take parameters (D-059)")
    if 1.0 in g["min_state_duration_s"]:
        raise NotPreregistered("1 s must not be in the duration grid (D-004a)")
    sw = cfg.get("secondary_lateral_sway")
    if not sw or sw.get("detrend", {}).get("method") != SWAY_DETREND or sw.get("sex_table_for_com") not in ("male", "female") \
            or not sw.get("min_frames_with_com") or not sw.get("measure_name"):
        raise NotPreregistered("config has no valid secondary_lateral_sway block (D-062)")
    return cfg


def slice_joints(joints: dict[str, JointSeries], a: int | None, b: int | None) -> dict[str, JointSeries]:
    out = {}
    for n, j in joints.items():
        sl = slice(a, None if b is None else b + 1)
        out[n] = JointSeries(j.joint_name, j.positions[sl], j.timestamps[sl], j.gap_reasons[sl],
                             None if j.confidences is None else j.confidences[sl])
    return out


def lateral_sway(filled, sway_cfg: dict) -> float:
    """Lateral CoM sway in torso lengths (D-062, proposed; secondary, exploratory; an adaptation of the idea in Zampagni et al. 2011,
    not a replication). Working CoM x (px) over the piece, minus its least-squares straight line on time, RMS of the residual,
    divided by the clip torso length (D-036). NaN where fewer than min_frames_with_com frames have a CoM or the torso is unknown."""
    if sway_cfg["detrend"]["method"] != SWAY_DETREND:
        raise ValueError("unknown detrending method")
    com = metrics.compute_com_working(oh.as_joint_series(filled), sway_cfg["sex_table_for_com"])
    pts = [(t, p[0]) for t, p in zip(com.timestamps, com.positions) if p is not None]
    torso = ai.torso_length(filled)
    if len(pts) < max(3, sway_cfg["min_frames_with_com"]) or torso.status != ai.TORSO_OK or not torso.median_px:
        return float("nan")
    t, x = np.array(pts, float).T
    slope, icpt = np.polyfit(t - t[0], x, 1)
    resid = x - (icpt + slope * (t - t[0]))
    return float(np.sqrt(np.mean(resid ** 2)) / torso.median_px)


def take_measures(filled, grid: dict, plateau_grid: dict, sway_cfg: dict | None = None) -> dict:
    """{('state', z, D): {'pelvis_immobile', 'hold_interaction'}, ('plateau', d, m): {'plateau_share'}, ('speed',): {...}}"""
    res = {}
    for z in grid["threshold_z"]:
        for D in grid["min_state_duration_s"]:
            r = sc.classify_clip(filled, threshold_z=z, min_state_duration_s=D)
            f = r.summary()["fraction_of_known"]
            if any(v is None for v in f.values()):
                res[("state", z, D)] = {"pelvis_immobile": np.nan, "hold_interaction": np.nan}
            else:
                res[("state", z, D)] = {"pelvis_immobile": f["immobility"] + f["hold_interaction"], "hold_interaction": f["hold_interaction"]}
    for d in plateau_grid["displacement_torso"]:
        for m in plateau_grid["min_duration_s"]:
            pr = ai.plateau_stops(filled, d, m)
            ok = pr.status == "ok"
            res[("plateau", d, m)] = {"plateau_share": pr.share_of_clip if ok else np.nan,
                                      "n_plateaus": float(len(pr.plateaus)) if ok else np.nan}
    s = ai.speed_summary(filled)
    res[("speed",)] = {"median_pelvis_speed": s["median"] if s["median"] is not None else np.nan}
    if sway_cfg is not None:
        res[SWAY_CELL] = {sway_cfg["measure_name"]: lateral_sway(filled, sway_cfg)}
    return res


def climber_values(takes: list[dict], min_takes: int = 1) -> dict:
    """takes: [{'climber','group','measures'}]. -> {(cell, measure): {climber: (group_level, value)}}; median over takes."""
    acc: dict = {}
    for t in takes:
        for cell, ms in t["measures"].items():
            for mname, v in ms.items():
                acc.setdefault((cell, mname), {}).setdefault((t["climber"], t["group"]), []).append(v)
    out = {}
    for key, per in acc.items():
        out[key] = {}
        for (c, g), vals in per.items():
            vals = [v for v in vals if v is not None and not np.isnan(v)]
            if len(vals) >= min_takes:
                out[key][c] = (g, float(np.median(vals)))
    return out


def group_tests(values: dict) -> dict:
    """values: {climber: (level_index, value)} -> Kruskal-Wallis H, p, epsilon^2; Spearman rho, p; group sizes."""
    from scipy import stats
    lv = np.array([v[0] for v in values.values()])
    x = np.array([v[1] for v in values.values()])
    groups = [x[lv == k] for k in sorted(set(lv))]
    out = {"n_climbers": len(x), "group_sizes": [len(g) for g in groups], "median_over_climbers": float(np.median(x)) if len(x) else np.nan,
           "share_climbers_zero": float(np.mean(x == 0)) if len(x) else np.nan}
    try:
        h, p = stats.kruskal(*groups)
        out.update(kw_H=float(h), kw_p=float(p), kw_epsilon2=float(h / (len(x) - 1)) if len(x) > 1 else np.nan)
    except ValueError:
        out.update(kw_H=np.nan, kw_p=np.nan, kw_epsilon2=np.nan)
    if len(set(lv)) > 1 and len(set(x)) > 1:
        r = stats.spearmanr(lv, x)
        out.update(spearman_rho=float(r.statistic), spearman_p=float(r.pvalue))
    else:
        out.update(spearman_rho=np.nan, spearman_p=np.nan)
    return out


def take_spread(takes: list[dict], min_takes: int = 1) -> dict:
    """{(cell, measure): (median over climbers with 2+ takes of the range of their take values, SD of the climber medians)}: how much a climber's
    takes differ from each other, against how much climbers differ."""
    acc: dict = {}
    for t in takes:
        for cell, ms in t["measures"].items():
            for mname, v in ms.items():
                if v is not None and not np.isnan(v):
                    acc.setdefault((cell, mname), {}).setdefault(t["climber"], []).append(v)
    out = {}
    for key, per in acc.items():
        per = {c: v for c, v in per.items() if len(v) >= min_takes}
        rng_ = [max(v) - min(v) for v in per.values() if len(v) >= 2]
        meds = [float(np.median(v)) for v in per.values()]
        out[key] = (float(np.median(rng_)) if rng_ else np.nan, float(np.std(meds, ddof=1)) if len(meds) > 1 else np.nan)
    return out


def evaluate(takes: list[dict], cfg: dict, min_takes: int = 1) -> list[dict]:
    """Every grid cell and measure; the primary cell is flagged. No cell is selected."""
    takes = [t for t in takes if "measures" in t]
    cv = climber_values(takes, min_takes)
    spread = take_spread(takes, min_takes)
    p, pp = cfg["primary"], cfg["plateau_grid"]["primary"]
    rows = []
    for (cell, mname), per in cv.items():
        vals = {c: (LEVELS.index(g) if isinstance(g, str) else g, v) for c, (g, v) in per.items()}
        secondary = cell == SWAY_CELL
        primary = ((cell[0] == "state" and cell[1] == p["threshold_z"] and cell[2] == p["min_state_duration_s"]) or
                   (cell[0] == "plateau" and cell[1] == pp["displacement_torso"] and cell[2] == pp["min_duration_s"]) or cell[0] == "speed") and not secondary
        w_, b_ = spread[(cell, mname)]
        rows.append({"measure": mname, "cell": "/".join(str(c) for c in cell), "block": "secondary_exploratory" if secondary else "main",
                     "primary": primary, **group_tests(vals),
                     "within_climber_range_median": w_, "between_climber_sd": b_})
    return rows


def load_takes(manifest: Path, cfg: dict) -> list[dict]:
    """Per take: climb window (manifest) -> D-030 fill -> usable piece (D-059) -> measures on the piece. A lost take keeps a 'usage' record only."""
    ucfg = cfg["usable_take"]
    takes = []
    with open(manifest) as f:
        for r in csv.DictReader(f):
            a = int(r["first_frame"]) if r.get("first_frame") else None
            b = int(r["last_frame"]) if r.get("last_frame") else None
            joints = metrics.load_keypoints_csv(Path(r["keypoints_csv"]).expanduser())
            filled = oh.fill_gaps(joints)
            piece = ut.usable_piece(filled, (a if a is not None else 0, b if b is not None else len(next(iter(joints.values())).positions) - 1), ucfg["min_piece_s"])
            t = {"climber": r["climber"], "group": r["group"], "usage": piece}
            if piece["status"] == "ok":
                t["measures"] = take_measures(ut.slice_filled(filled, piece["first"], piece["last"]), cfg["grid"], cfg["plateau_grid"], cfg.get("secondary_lateral_sway"))
            takes.append(t)
    return takes


def usage_report(takes: list[dict]) -> list[dict]:
    """Per group, aggregates only: takes, takes lost (by reason), climbers, climbers lost, share of window frames cropped (mean over takes with a window)."""
    rows = []
    for g in sorted({t["group"] for t in takes}, key=lambda x: LEVELS.index(x) if x in LEVELS else 99):
        ts = [t for t in takes if t["group"] == g]
        climbers = {t["climber"] for t in ts}
        kept = {t["climber"] for t in ts if t["usage"]["status"] == "ok"}
        cr = [t["usage"]["share_cropped"] for t in ts if t["usage"]["n_window"] > 0]
        rows.append({"group": g, "n_takes": len(ts), "n_takes_lost": sum(t["usage"]["status"] != "ok" for t in ts),
                     "lost_too_short": sum(t["usage"]["status"] == "too_short" for t in ts),
                     "lost_no_usable_or_empty": sum(t["usage"]["status"] in ("no_usable_frames", "empty_window") for t in ts),
                     "n_climbers": len(climbers), "n_climbers_lost": len(climbers - kept),
                     "mean_share_cropped": float(np.mean(cr)) if cr else np.nan,
                     "median_share_cropped": float(np.median(cr)) if cr else np.nan})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--usage-out", required=True, help="per-group usable-take counts (aggregates only), outside the repo")
    a = ap.parse_args(argv)
    cfg = check_config()
    for pth in (a.manifest, a.out):
        if REPO in Path(pth).expanduser().resolve().parents:
            raise SystemExit("manifest and output must be outside the repo (no ids or per-climber values in the repo)")
    takes = load_takes(Path(a.manifest).expanduser(), cfg)
    min_takes = cfg["usable_take"]["min_takes_per_climber"]          # 1 (D-059): one usable take is enough
    if REPO in Path(a.usage_out).expanduser().resolve().parents:
        raise SystemExit("--usage-out must be outside the repo")
    urows = usage_report(takes)
    with open(Path(a.usage_out).expanduser(), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(urows[0])); w.writeheader(); w.writerows(urows)
    rows = evaluate(takes, cfg, min_takes)
    with open(Path(a.out).expanduser(), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    n_main = sum(r["block"] == "main" for r in rows); n_sec = len(rows) - n_main
    print(f"wrote {len(rows)} rows; primary rows flagged; no cell selected by result; tests (2 per row): main {2 * n_main}, "
          f"secondary exploratory {2 * n_sec}, all {2 * len(rows)} (the secondary block is counted among them)")


if __name__ == "__main__":
    main()
