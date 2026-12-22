"""
Step 0.5.5 stage 4: route-colour matching rule (D-017c, protocol MATCH_PROTOCOL.md), fitted on RULE-SETTING photos
only. Exploratory. No rule-checking photo and no volume photo is read: ids are asserted against split.csv.

Pure functions (fit_rule, classify, logo, group_values, best_saturation_cut) carry no image or file access and are
unit-tested on synthetic data (tests/test_colour_match.py). main() reads the reviewed arm-B central masks
(central_masks.json + central_review_final.csv), the sRGB photos, and writes
  match_units_rule_setting.csv, match_rule_setting.md, match_frozen_rule.json.

usage (repo root, NumPy 2.3.2 env): ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.5/colour_match.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
import hold_detection as hd  # noqa: E402

SRGB = REPO / "training/calibration_photos/srgb"
PERIOD = 180.0
CLASS_MAP = {"green": "green", "white": "white", "blue": "blue", "pink": "pink_red", "red": "pink_red",
             "purple": "purple", "yellow": "yellow", "orange": "orange"}  # D-017c: pink and red merged
CLASS_BAND = {"green": "V0", "white": "V0-V1", "blue": "V1-V3", "pink_red": "V2-V5", "purple": "V5-V7",
              "yellow": "V7-V8", "orange": "V8+"}  # pink_red = union of D-017a pink V2-V5 and red V3-V5
UNASSIGNED = "unassigned"


def circ_dist(a: float, b: float) -> float:
    d = abs(a - b) % PERIOD
    return min(d, PERIOD - d)


def circ_mean(hues) -> float:
    return hd.circular_mean_hue(np.asarray(list(hues), dtype=float))


def group_values(photos: list[dict], class_map: dict = CLASS_MAP) -> list[dict]:
    """photos: dicts with folder, group_id, hue, s, v. One row per group: circular mean hue of photo hues, median of
    photo S and V medians (D-017c). Groups never span folders."""
    by: dict = defaultdict(list)
    for p in photos:
        by[(p["folder"], p["group_id"])].append(p)
    out = []
    for (folder, gid), ps in sorted(by.items()):
        out.append(dict(folder=folder, group_id=gid, cls=class_map[folder], n_photos=len(ps),
                        hue=circ_mean(p["hue"] for p in ps), s=float(np.median([p["s"] for p in ps])),
                        v=float(np.median([p["v"] for p in ps]))))
    return out


def best_saturation_cut(white_s: list[float], other_s: list[float]) -> tuple[float, dict]:
    """s*: the cut on group median S maximising balanced accuracy of white (achromatic: S < t) against all other
    groups (chromatic: S >= t). Candidates are midpoints between consecutive distinct S values; ties go to the
    midpoint of the tied range of candidates (the stage 3 Family A rule)."""
    if not white_s or not other_s:
        raise ValueError("need at least one white and one chromatic group")
    vals = sorted(set(white_s) | set(other_s))
    if len(vals) < 2:
        raise ValueError("no candidate cut")
    cands = [(a + b) / 2.0 for a, b in zip(vals[:-1], vals[1:])]
    best, scored = -1.0, []
    for t in cands:
        tpr = sum(s < t for s in white_s) / len(white_s)
        tnr = sum(s >= t for s in other_s) / len(other_s)
        ba = (tpr + tnr) / 2.0
        scored.append((t, ba))
        best = max(best, ba)
    tied = [t for t, ba in scored if abs(ba - best) < 1e-12]
    return (min(tied) + max(tied)) / 2.0, dict(balanced_accuracy=best, n_tied=len(tied), tied_lo=min(tied),
                                              tied_hi=max(tied))


def fit_rule(groups: list[dict], gated: bool) -> dict:
    """Fit mu_c, r_c (and s*, v* if gated) on the given groups only (D-017c).
    r_c = largest leave-one-group-out distance of a class-c group to mu_c computed without it (0 if the class has
    one group: flagged in `single_group_classes`)."""
    hue_classes = sorted({g["cls"] for g in groups if not (gated and g["cls"] == "white")})
    mu, r, single = {}, {}, []
    for c in hue_classes:
        hs = [g["hue"] for g in groups if g["cls"] == c]
        mu[c] = circ_mean(hs)
        if len(hs) < 2:
            r[c] = 0.0
            single.append(c)
        else:
            r[c] = max(circ_dist(h, circ_mean(hs[:i] + hs[i + 1:])) for i, h in enumerate(hs))
    rule = dict(gated=gated, mu=mu, r=r, single_group_classes=single)
    if gated:
        w = [g for g in groups if g["cls"] == "white"]
        o = [g for g in groups if g["cls"] != "white"]
        s_star, info = best_saturation_cut([g["s"] for g in w], [g["s"] for g in o])
        rule.update(s_star=s_star, v_star=min(g["v"] for g in w), s_fit=info)
    return rule


def classify(rule: dict, hue: float, s: float, v: float) -> str:
    if rule["gated"] and s < rule["s_star"]:
        return "white" if v >= rule["v_star"] else UNASSIGNED
    best_c, best_d = None, float("inf")
    for c, m in rule["mu"].items():
        d = circ_dist(hue, m)
        if d < best_d:
            best_c, best_d = c, d
    if best_c is None or best_d > rule["r"][best_c] + 1e-9:
        return UNASSIGNED
    return best_c


def logo(groups: list[dict], gated: bool) -> list[dict]:
    """Leave-one-group-out: every parameter (s*, v*, mu, r) refitted without the left-out group."""
    rows = []
    for i, g in enumerate(groups):
        rest = groups[:i] + groups[i + 1:]
        try:
            rule = fit_rule(rest, gated)
            pred = classify(rule, g["hue"], g["s"], g["v"])
        except ValueError:
            pred = UNASSIGNED
        outcome = "correct" if pred == g["cls"] else ("unassigned" if pred == UNASSIGNED else "wrong class")
        rows.append(dict(group_id=g["group_id"], cls=g["cls"], pred=pred, outcome=outcome))
    return rows


# ---------------------------------------------------------------- image side (main only)

def photo_values(img: np.ndarray, poly, erode_px: int, drop_clipped: bool = False) -> dict:
    import cv2
    n, n_er, fallback, _, sample = hd.compute_mask_pixel_counts(img.shape, poly, erode_px)
    clipped_share = float((img[sample] == 255).any(axis=1).mean())
    px_mask = sample
    if drop_clipped:
        keep = ~(img == 255).any(axis=2)
        if (sample & keep).any():
            px_mask = sample & keep
    hsv = cv2.cvtColor(img[px_mask].reshape(1, -1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    return dict(hue=hd.circular_mean_hue(hsv[:, 0]), s=float(np.median(hsv[:, 1])), v=float(np.median(hsv[:, 2])),
                hue_plain_median=float(np.median(hsv[:, 0])), sample_px=int(px_mask.sum()), mask_px=n,
                used_fallback=bool(fallback), clipped_share=clipped_share)


def own_hold_sqrt_area_median() -> float:
    """Median sqrt-area (px, native 3024x4032) of the author's own v5 `hold` polygons: geometry only, no colour."""
    root = REPO / "training/own/export_v5"
    import yaml  # type: ignore
    names = yaml.safe_load((root / "data.yaml").read_text())["names"]
    hold_id = [i for i, n in enumerate(names) if str(n).lower() in ("hold", "holds")][0]  # export v5 names 'Holds'
    W, H = 3024, 4032
    out = []
    for lab in root.glob("*/labels/*.txt"):
        for ln in lab.read_text().splitlines():
            p = ln.split()
            if len(p) < 7 or int(p[0]) != hold_id:
                continue
            xy = np.array(p[1:], dtype=float).reshape(-1, 2) * [W, H]
            x, y = xy[:, 0], xy[:, 1]
            area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
            if area > 0:
                out.append(math.sqrt(area))
    return float(np.median(out))


def load_units():
    import cv2
    cm = json.loads((HERE / "central_masks.json").read_text())
    review = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "central_review_final.csv"))}
    split = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "split.csv"))}
    ref_sq = own_hold_sqrt_area_median()
    rows = []
    for pid, rv in sorted(review.items()):
        assert split[pid]["set"] == "rule_setting", f"{pid} is not rule_setting"
        assert split[pid]["folder"] != "volumes", pid
        if rv["status"] != "usable":
            continue
        p = cm["photos"][pid]
        poly = [tuple(xy) for xy in p["detections"][p["selected"]]["polygon"]]
        img = cv2.imread(str(SRGB / f"{pid}.png"))
        base = photo_values(img, poly, hd.DEFAULT_MASK_ERODE_PX)
        chk = hd.sample_hsv_stats(img, poly)  # the runtime function must give the same numbers
        assert abs(chk["hue"] - base["hue"]) < 1e-9 and chk["s"] == base["s"] and chk["v"] == base["v"], pid
        sqrt_area = math.sqrt(base["mask_px"])
        prop_px = max(0, round(hd.DEFAULT_MASK_ERODE_PX * sqrt_area / ref_sq))
        rows.append(dict(photo_id=pid, folder=rv["folder"], group_id=split[pid]["group_id"],
                         flag_mixed=int(rv["flag_mixed"]), prop_erode_px=prop_px, **base,
                         e0=photo_values(img, poly, 0), eprop=photo_values(img, poly, prop_px),
                         clip=photo_values(img, poly, hd.DEFAULT_MASK_ERODE_PX, drop_clipped=True)))
    return rows, ref_sq


def flat(rows, key):
    out = []
    for r in rows:
        src = r if key == "base" else r[key]
        out.append(dict(folder=r["folder"], group_id=r["group_id"], flag_mixed=r["flag_mixed"], hue=src["hue"],
                        s=src["s"], v=src["v"], photo_id=r["photo_id"]))
    return out


def summarise_logo(rows):
    t = Counter((r["cls"], r["outcome"]) for r in rows)
    classes = sorted({r["cls"] for r in rows})
    lines = ["| class | groups | correct | wrong class | unassigned |", "|---|---|---|---|---|"]
    for c in classes:
        n = sum(1 for r in rows if r["cls"] == c)
        lines.append(f"| {c} | {n} | {t[(c,'correct')]} | {t[(c,'wrong class')]} | {t[(c,'unassigned')]} |")
    bad = [f"{r['group_id']} ({r['cls']}) -> {r['pred']}" for r in rows if r["outcome"] != "correct"]
    return lines, bad


def rule_block(name, groups, gated):
    rule = fit_rule(groups, gated)
    L = [f"### {name}", ""]
    if gated:
        L.append(f"s\\* = {rule['s_star']:.2f} (balanced accuracy {rule['s_fit']['balanced_accuracy']:.3f}, "
                 f"{rule['s_fit']['n_tied']} tied cuts in {rule['s_fit']['tied_lo']:.2f} to {rule['s_fit']['tied_hi']:.2f}); "
                 f"v\\* = {rule['v_star']:.1f}.")
        L.append("")
    L += ["| class | groups | mu (OpenCV H) | r (H units) |", "|---|---|---|---|"]
    for c, m in rule["mu"].items():
        L.append(f"| {c} | {sum(1 for g in groups if g['cls']==c)} | {m:.2f} | {rule['r'][c]:.2f} |")
    if rule["single_group_classes"]:
        L.append(f"\nSingle-group classes (r = 0): {rule['single_group_classes']}")
    lg = logo(groups, gated)
    lines, bad = summarise_logo(lg)
    L += ["", "Leave-one-group-out (every parameter refitted without the left-out group):", ""] + lines
    L += ["", "Not correct: " + ("; ".join(bad) if bad else "none"), ""]
    return rule, lg, L


def main() -> None:
    rows, ref_sq = load_units()
    main_rows = [r for r in rows if r["folder"] != "black"]
    black = [r for r in rows if r["folder"] == "black"]
    sets = {"primary (all usable, 5 px)": flat(main_rows, "base"),
            "flagged removed": [x for x in flat(main_rows, "base") if not x["flag_mixed"]],
            "clipped pixels removed": flat(main_rows, "clip"),
            "erosion 0 px": flat(main_rows, "e0"),
            "erosion proportional": flat(main_rows, "eprop")}
    md = ["# Stage 4 route-colour matching, rule-setting fit (generated by colour_match.py)", "",
          "Exploratory fit on rule-setting groups only (protocol `MATCH_PROTOCOL.md`, D-017c proposed). **Not a test.** "
          "Masks: author-reviewed arm-B central masks (`central_review_final.csv`); 5 px erosion unvalidated; sRGB photos.",
          "", "**What leave-one-group-out cannot show:** every rule-setting object belongs to a route colour, so it shows "
          "own-class acceptance and wrong-class errors only. It cannot show rejection of grey or off-palette objects.", "",
          f"Photos used: {len(main_rows)} usable non-black rule-setting photos; black {len(black)} (apart). "
          f"Reference scale for proportional erosion: median sqrt-area of own v5 hold polygons = {ref_sq:.1f} px.", ""]
    frozen = {}
    for name, ph in sets.items():
        groups = group_values(ph)
        md += [f"## {name}", "", f"{len(groups)} groups from {len(ph)} photos.", ""]
        for variant, gated in (("gated", True), ("no-gate", False)):
            rule, _, L = rule_block(f"{name}: {variant}", groups, gated)
            md += L
            if name.startswith("primary"):
                frozen[variant] = dict(rule=rule, n_groups={c: sum(1 for g in groups if g['cls'] == c) for c in
                                                            sorted({g['cls'] for g in groups})})
    # diagnostic: pink and red kept apart (description only)
    pr = group_values(sets["primary (all usable, 5 px)"], class_map={**CLASS_MAP, "pink": "pink", "red": "red"})
    md += ["## Diagnostic: pink and red kept as two classes (description only)", ""]
    _, _, L = rule_block("pink and red separate: gated", pr, True)
    md += L
    # black apart, frozen primary rule
    md += ["## Black (different camera, originals not available), apart; frozen primary rule, per photo", "",
           "| photo | hue | S | V | gated | no-gate |", "|---|---|---|---|---|---|"]
    for r in black:
        md.append(f"| {r['photo_id'][-8:]} | {r['hue']:.1f} | {r['s']:.0f} | {r['v']:.0f} | "
                  f"{classify(frozen['gated']['rule'], r['hue'], r['s'], r['v'])} | "
                  f"{classify(frozen['no-gate']['rule'], r['hue'], r['s'], r['v'])} |")
    (HERE / "match_rule_setting.md").write_text("\n".join(md) + "\n")
    with open(HERE / "match_units_rule_setting.csv", "w", newline="") as f:
        cols = ["photo_id", "folder", "group_id", "flag_mixed", "hue", "s", "v", "hue_plain_median", "sample_px",
                "mask_px", "used_fallback", "clipped_share", "prop_erode_px"]
        w = csv.writer(f)
        w.writerow(cols + ["hue_e0", "s_e0", "v_e0", "hue_eprop", "s_eprop", "v_eprop", "hue_clip", "s_clip", "v_clip"])
        for r in rows:
            w.writerow([r[c] for c in cols] + [r["e0"]["hue"], r["e0"]["s"], r["e0"]["v"], r["eprop"]["hue"],
                                               r["eprop"]["s"], r["eprop"]["v"], r["clip"]["hue"], r["clip"]["s"],
                                               r["clip"]["v"]])
    out = dict(protocol="MATCH_PROTOCOL.md", decision="D-017c (proposed)", fitted_on="rule_setting only, primary set",
               class_bands=CLASS_BAND, **frozen)
    (HERE / "match_frozen_rule.json").write_text(json.dumps(out, indent=2) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
