"""
Step 0.5.5 stage 3, step 2 (STAGE3_PROTOCOL.md): RULE-SETTING SET ONLY. Builds the unit table (volumes, holds on the
volume photos, the selected hold object of every usable colour photo incl. black), fits Family A and Family B,
writes plots. The rule-checking set is never read here (the script asserts every photo is rule_setting).

Units (protocol section 1): volume polygon pixels = smallest-polygon-owner pixels, eroded 5 px (unvalidated);
hold-on-volume likewise; colour-photo object = arm B's central mask eroded as in Stage 1 (central_masks.json),
photos usable per central_review_final.csv (flagged photos included). Colour = median HSV (and L*a*b*).

usage (repo root): ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.5/stage3_rule_setting.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))
import hold_detection as hd  # noqa: E402
import colour_stats as cs  # noqa: E402
import stage3_rules as rules  # noqa: E402
import volume_mask_check as vmc  # noqa: E402

SRGB = REPO / "training/calibration_photos/srgb"
EXPORT = REPO / "training/calibration_photos/volumes_corrected_v1"
COLOURS = ["green", "white", "blue", "pink", "red", "purple", "yellow", "orange"]
GROUP_ORDER = ["volume", "holds on volumes"] + COLOURS + ["black"]


def sample_stats(img: np.ndarray, sample: np.ndarray) -> dict:
    """Same statistics as colour_stats.photo_stats, for any sample mask."""
    px = img[sample]
    hsv = cv2.cvtColor(px.reshape(1, -1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    lab = cv2.cvtColor((px.astype(np.float32) / 255.0).reshape(1, -1, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3)
    hm, _ = cs.circ(hsv[:, 0])
    out = dict(sample_px=int(sample.sum()), h_circ_mean=round(hm, 2), s_median=float(np.median(hsv[:, 1])),
               v_median=float(np.median(hsv[:, 2])))
    for k, i in (("L", 0), ("a", 1), ("b", 2)):
        out[f"{k}_median"] = round(float(np.median(lab[:, i])), 2)
    return out


def colour_photo_units(split) -> tuple[list[dict], list[dict]]:
    cm = json.loads((HERE / "central_masks.json").read_text())
    review = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "central_review_final.csv"))}
    units, excl = [], []
    for pid, rv in sorted(review.items()):
        assert split[pid]["set"] == "rule_setting", pid
        if rv["status"] != "usable":
            excl.append(dict(unit=pid, reason=f"not usable in central_review_final.csv: {rv['exclusion_reason']}"))
            continue
        p = cm["photos"][pid]
        poly = [tuple(xy) for xy in p["detections"][p["selected"]]["polygon"]]
        img = cv2.imread(str(SRGB / f"{pid}.png"))
        _, eroded, _, _, sample = hd.compute_mask_pixel_counts(img.shape, poly, hd.DEFAULT_MASK_ERODE_PX)
        units.append(dict(unit_id=pid, kind="colour_photo", group=rv["folder"], photo_id=pid,
                          group_id=split[pid]["group_id"], flag_mixed=int(rv["flag_mixed"]), is_volume=0,
                          **sample_stats(img, sample)))
    return units, excl


def volume_photo_units(split) -> tuple[list[dict], list[dict]]:
    index = {r["photo_id"]: r for r in csv.DictReader(open(vmc.Path(HERE) / "volume_pack_index.csv"))}
    names = vmc.protocol_names(vmc.load_class_names(EXPORT / "data.yaml"))
    assert names is not None
    units, excl = [], []
    for img_path, lab in vmc.read_export(EXPORT):
        pid = vmc.photo_id_of(img_path.stem)
        if split[pid]["set"] != "rule_setting":
            continue  # rule-checking photos are not opened
        W, H = int(index[pid]["width"]), int(index[pid]["height"])
        labelled = []
        for line_no, line in enumerate(lab.read_text().splitlines(), 1):
            t = line.split()
            if t:
                pts = np.array(t[1:], float).reshape(-1, 2) * [W, H]
                labelled.append((line_no, names[int(t[0])], [(x, y) for x, y in pts]))
        img = cv2.imread(str(SRGB / f"{pid}.png"))
        assert img.shape[:2] == (H, W), (pid, img.shape)
        owner, _ = vmc.owner_map((H, W), [p for _, _, p in labelled])
        for i, (line_no, cls, _) in enumerate(labelled):
            sample = vmc.erode(owner == i)
            uid = f"{pid}#{line_no}"
            if not sample.any():
                excl.append(dict(unit=uid, reason=f"{cls}: sample empty after erosion"))
                continue
            units.append(dict(unit_id=uid, kind=cls, group="volume" if cls == "volume" else "holds on volumes",
                              photo_id=pid, group_id=split[pid]["group_id"], flag_mixed="", is_volume=int(cls == "volume"),
                              **sample_stats(img, sample)))
    return units, excl


def counts_table(units, pred, y) -> list[dict]:
    rows = []
    for g in GROUP_ORDER:
        idx = [i for i, u in enumerate(units) if u["group"] == g]
        if not idx:
            continue
        called = int(sum(pred[i] for i in idx))
        rows.append(dict(group=g, units=len(idx), groups=len({units[i]["group_id"] for i in idx}),
                         called_volume=called, called_not_volume=len(idx) - called))
    return rows


def md_counts(title, rows) -> list[str]:
    out = [f"**{title}**", "", "| group | units (groups) | called volume | called not volume |", "|---|---|---|---|"]
    for r in rows:
        tag = " (different camera, originals not available)" if r["group"] == "black" else ""
        if r["group"] == "volume":
            out.append(f"| volume | {r['units']} ({r['groups']}) | {r['called_volume']} of {r['units']} | "
                       f"missed: {r['called_not_volume']} of {r['units']} |")
        else:
            out.append(f"| {r['group']}{tag} | {r['units']} ({r['groups']}) | wrongly called volume: "
                       f"{r['called_volume']} of {r['units']} | {r['called_not_volume']} |")
    return out


def scatter_plots(units, fa, fb, path_sv, path_hs, path_strip):
    st = cs.STYLE
    def style(g):
        if g == "volume":
            return "#555555", "#000000", "*"
        if g == "holds on volumes":
            return "#ffffff", "#1a1a1a", "o"
        return st[g]
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.6), sharey=True)
    for panel, (title, groups) in enumerate((("volume against holds on volumes, white and coloured groups",
                                             [g for g in GROUP_ORDER if g != "black"]),
                                            ("volume against black (different camera, originals not available), "
                                             "shown apart", ["volume", "black"]))):
        for g in groups:
            fc, ec, m = style(g)
            pts = [(u["s_median"], u["v_median"]) for u in units if u["group"] == g]
            ax[panel].scatter([p[0] for p in pts], [p[1] for p in pts], s=90 if g == "volume" else 38, c=fc,
                              edgecolors=ec, linewidths=0.9, marker=m, label=f"{g} (n={len(pts)})",
                              alpha=0.95 if g == "volume" else 0.8, zorder=3 if g == "volume" else 2)
        ax[panel].axvline(fa["t"], color="#999999", lw=1.0, ls="--", label=f"Family A: S = {fa['t']:.1f}")
        xs = np.linspace(0, 255, 50)
        w1, w2 = fb["w"]
        ax[panel].plot(xs, -(w1 * xs / 255 + fb["b"]) / w2 * 255, color="#111111", lw=1.0, ls=":",
                       label="Family B boundary")
        ax[panel].set_xlim(0, 258)
        ax[panel].set_ylim(0, 258)
        ax[panel].set_xlabel("saturation, median (0-255)")
        ax[panel].set_title(title, fontsize=9)
        ax[panel].legend(fontsize=7, loc="lower right")
        ax[panel].spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("value, median (0-255)")
    fig.suptitle("Stage 3, rule-setting set only: value against saturation per object; star = volume. "
                 "Fitted rules drawn (fitted on these units).", fontsize=9)
    fig.tight_layout()
    fig.savefig(path_sv, dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    for g in GROUP_ORDER:
        fc, ec, m = style(g)
        pts = [(u["h_circ_mean"], u["s_median"]) for u in units if u["group"] == g]
        if pts:
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=90 if g == "volume" else 34, c=fc, edgecolors=ec,
                       linewidths=0.9, marker=m, label=f"{g} (n={len(pts)})", alpha=0.85)
    ax.axhline(fa["t"], color="#999999", lw=1.0, ls="--")
    ax.set_xlabel("hue, circular mean (OpenCV 0-179; unstable where S is low)")
    ax.set_ylabel("saturation, median (0-255)")
    ax.set_title("Stage 3, rule-setting set only: hue against saturation (hue is not a feature of either family); "
                 "black is a separate group", fontsize=9)
    ax.legend(fontsize=7, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path_hs, dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(13, 5.2))
    rng = np.random.default_rng(20261221)  # jitter only
    for k, (key, lab) in enumerate((("s_median", "saturation, median (0-255)"), ("v_median", "value, median (0-255)"))):
        for xi, g in enumerate(GROUP_ORDER):
            fc, ec, m = style(g)
            vals = [u[key] for u in units if u["group"] == g]
            ax[k].scatter(xi + rng.uniform(-0.18, 0.18, len(vals)), vals, s=70 if g == "volume" else 30, c=fc,
                          edgecolors=ec, linewidths=0.9, marker=m, alpha=0.9)
        ax[k].set_xticks(range(len(GROUP_ORDER)))
        ax[k].set_xticklabels([g.replace(" ", "\n") if g != "black" else "black\n(different\ncamera)" for g in GROUP_ORDER],
                              fontsize=7)
        ax[k].set_ylabel(lab)
        ax[k].spines[["top", "right"]].set_visible(False)
        ax[k].set_ylim(0, 258)
    ax[0].axhline(fa["t"], color="#999999", lw=1.0, ls="--")
    fig.suptitle("Stage 3, rule-setting set only: per-object medians by group; black apart (rightmost). "
                 "Dashed = Family A cut-off.", fontsize=9)
    fig.tight_layout()
    fig.savefig(path_strip, dpi=150)
    plt.close(fig)


def main() -> None:
    split = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "split.csv"))}
    u1, e1 = colour_photo_units(split)
    u2, e2 = volume_photo_units(split)
    units, excl = u2 + u1, e1 + e2
    assert all(split[u["photo_id"]]["set"] == "rule_setting" for u in units)
    # cross-check of the colour-photo units against the committed Stage 1 table (same method)
    ref = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "colour_per_photo.csv"))}
    for u in u1:
        for k in ("s_median", "v_median", "h_circ_mean", "sample_px"):
            assert abs(float(ref[u["photo_id"]][k]) - float(u[k])) < 1e-6, (u["photo_id"], k)
    fields = ["unit_id", "kind", "group", "photo_id", "group_id", "flag_mixed", "is_volume", "sample_px",
              "h_circ_mean", "s_median", "v_median", "L_median", "a_median", "b_median"]
    with open(HERE / "stage3_units_rule_setting.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(units)
    y = np.array([u["is_volume"] for u in units], bool)
    S = np.array([u["s_median"] for u in units])
    V = np.array([u["v_median"] for u in units])
    fa = rules.fit_threshold(S, y)
    X = np.column_stack([S / 255.0, V / 255.0])
    fb = rules.fit_logistic(X, y)
    pa = rules.predict_threshold(S, fa["t"])
    pb = rules.predict_logistic(X, fb["w"], fb["b"])
    (HERE / "stage3_frozen_rules.json").write_text(json.dumps(dict(
        note="fitted on the rule-setting set only (STAGE3_PROTOCOL.md); frozen; not refitted on any other data",
        n_units=len(units), n_volume=int(y.sum()), family_A=dict(rule="volume if S <= t", **fa),
        family_B=dict(rule="volume if w1*S/255 + w2*V/255 + b >= 0", **fb)), indent=1))
    scatter_plots(units, fa, fb, HERE / "plots/stage3_scatter_SV.png", HERE / "plots/stage3_scatter_HS.png",
                  HERE / "plots/stage3_strips_SV.png")
    flagged = [i for i, u in enumerate(units) if u["flag_mixed"] == 1]
    clean = [i for i, u in enumerate(units) if u["flag_mixed"] != 1]
    md = ["# Stage 3 rule-setting numbers (generated by stage3_rule_setting.py)", "",
          "Rule-setting set only. **The rules were fitted on these units, so every figure below is optimistic and is "
          "not a test.** Nothing from the rule-checking set was read. Protocol: `STAGE3_PROTOCOL.md`.", "",
          f"Units: {len(units)} (volume {int(y.sum())}; not volume {int((~y).sum())}); excluded units listed at the "
          "end. Per-unit table: `stage3_units_rule_setting.csv`. Frozen rules: `stage3_frozen_rules.json`.", "",
          "## Fitted rules", "",
          f"- **Family A:** volume if S <= **{fa['t']:.2f}**. Best balanced accuracy on these units "
          f"{fa['best_balanced_accuracy']:.4f}; {fa['n_candidates']} candidate cut-offs, {fa['n_tied']} tied at the "
          f"maximum (range {fa['tied_min']:.2f} to {fa['tied_max']:.2f}; t is the midpoint).",
          f"- **Family B:** volume if {fb['w'][0]:.4f}*S/255 + {fb['w'][1]:.4f}*V/255 + {fb['b']:.4f} >= 0. "
          f"Converged: {fb['converged']} in {fb['iterations']} iterations; C = {fb['C']}.", ""]
    for name, pred in (("Family A", pa), ("Family B", pb)):
        md += md_counts(f"{name}, all rule-setting units (fit)", counts_table(units, pred, y)) + [""]
        tot_nv = int((~y).sum())
        md += [f"Totals: volumes called volume {int((pred & y).sum())} of {int(y.sum())}; volumes missed "
               f"{int((~pred & y).sum())}; non-volumes called volume {int((pred & ~y).sum())} of {tot_nv} "
               f"(of which black {sum(1 for i, u in enumerate(units) if u['group']=='black' and pred[i])} of "
               f"{sum(1 for u in units if u['group']=='black')}).", ""]
        nb = [i for i, u in enumerate(units) if u["group"] != "black"]
        md += [f"Without black: non-volumes called volume {sum(1 for i in nb if pred[i] and not y[i])} of "
               f"{sum(1 for i in nb if not y[i])}; balanced accuracy {rules.balanced_accuracy(pred[nb], y[nb]):.4f} "
               f"(with black {rules.balanced_accuracy(pred, y):.4f}).", ""]
        md += [f"Sensitivity, flagged-mixed colour photos removed (not used to fit): non-volumes called volume "
               f"{sum(1 for i in clean if pred[i] and not y[i])} of {sum(1 for i in clean if not y[i])}; "
               f"balanced accuracy {rules.balanced_accuracy(pred[clean], y[clean]):.4f}.", ""]
    md += ["## Per-group medians of the colour features (descriptive)", "",
           "| group | units | S min / median / max | V min / median / max |", "|---|---|---|---|"]
    for g in GROUP_ORDER:
        v = [u for u in units if u["group"] == g]
        if v:
            s = [u["s_median"] for u in v]
            vv = [u["v_median"] for u in v]
            md.append(f"| {g}{' (different camera, originals not available)' if g == 'black' else ''} | {len(v)} | "
                      f"{min(s):.0f} / {np.median(s):.0f} / {max(s):.0f} | {min(vv):.0f} / {np.median(vv):.0f} / "
                      f"{max(vv):.0f} |")
    md += ["", "Plots: `plots/stage3_scatter_SV.png`, `plots/stage3_scatter_HS.png`, `plots/stage3_strips_SV.png` "
           "(black always apart).", "", "## Units excluded here", "", "| unit | reason |", "|---|---|"]
    md += [f"| {e['unit']} | {e['reason']} |" for e in excl if "central_review_final" not in e["reason"]]
    md += ["", f"(Colour photos not usable in `central_review_final.csv`: "
           f"{sum(1 for e in excl if 'central_review_final' in e['reason'])}; Stage 1 list.)"]
    (HERE / "stage3_rule_setting.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
