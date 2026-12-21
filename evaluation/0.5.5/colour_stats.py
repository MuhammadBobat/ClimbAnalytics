"""
Step 0.5.5 stage 1, item 4 (PROTOCOL.md section 4 and addendum A5): descriptive colour statistics of the
RULE-SETTING photos only. No cut-off, no classifier, no accuracy figure.

Inputs (committed before this script was first run): central_masks.json (arm B polygons; selected index),
central_review.csv (usable / excluded, mixed flags), the sRGB photos in training/calibration_photos/srgb/.
Sample per photo: the selected mask eroded by hold_detection.DEFAULT_MASK_ERODE_PX (5 px, UNVALIDATED) via
hold_detection.compute_mask_pixel_counts, exactly as central_masks.py.

Per photo: HSV (OpenCV COLOR_BGR2HSV, H 0-179) hue circular mean and circular SD (angles 2H degrees, reported in
OpenCV units), plain hue median (as hold_detection.match_colour), S and V median and IQR; CIELAB (OpenCV, float sRGB
0-1, D65) L*, a*, b* median and IQR.

Per colour (unit: photo): ranges of per-photo medians; overlap of A with B = A's photos whose medians fall inside B's
minimum-to-maximum range on (i) S and V, (ii) hue arc + S + V, (iii) L*, a*, b*. Two versions: all usable photos and
flagged photos removed. Black: different camera, originals not available, reported on its own, never in a shared table or plot (addendum A3).

usage (repo root): python3.14 evaluation/0.5.5/colour_stats.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
import hold_detection as hd  # noqa: E402

SRGB = REPO / "training/calibration_photos/srgb"
COLOURS = ["green", "white", "blue", "pink", "red", "purple", "yellow", "orange"]  # D-017a grade order, black apart
STYLE = {  # point fill, edge, marker: the hold colour itself, plus a distinct shape so identity is not colour alone
    "green": ("#2ca02c", "#1a1a1a", "o"), "white": ("#f2f2f2", "#1a1a1a", "s"), "blue": ("#1f4fbf", "#1a1a1a", "^"),
    "pink": ("#ff4fa3", "#1a1a1a", "D"), "red": ("#c81e1e", "#1a1a1a", "v"), "purple": ("#7b3fa0", "#1a1a1a", "P"),
    "yellow": ("#f2c80f", "#1a1a1a", "X"), "orange": ("#ff7f0e", "#1a1a1a", "h"), "black": ("#222222", "#888888", "o"),
}


def circ(h: np.ndarray) -> tuple[float, float]:
    """Circular mean and circular SD of OpenCV hue (0-179, period 180), both in OpenCV units."""
    t = np.deg2rad(h.astype(float) * 2.0)
    c, s = np.cos(t).mean(), np.sin(t).mean()
    r = min(1.0, math.hypot(c, s))
    mean = (math.degrees(math.atan2(s, c)) / 2.0) % 180.0
    if mean >= 180.0 - 1e-9:  # a mean a hair below 0 wraps to 180; 0 and 180 are the same hue
        mean = 0.0
    sd = math.degrees(math.sqrt(max(0.0, -2.0 * math.log(r)))) / 2.0 if r > 0 else float("inf")
    return mean, sd


def iqr(x: np.ndarray) -> float:
    q1, q3 = np.percentile(x, [25, 75])
    return float(q3 - q1)


def arc(values: list[float], period: float = 180.0) -> tuple[float, float]:
    """Smallest circular arc covering all values: (start, length), going upwards from start."""
    v = sorted(x % period for x in values)
    if len(v) == 1:
        return v[0], 0.0
    gaps = [(v[(i + 1) % len(v)] - v[i]) % period for i in range(len(v))]
    i = int(np.argmax(gaps))
    start = v[(i + 1) % len(v)]
    return start, period - gaps[i]


def in_arc(x: float, a: tuple[float, float], period: float = 180.0) -> bool:
    return (x - a[0]) % period <= a[1] + 1e-9


def photo_stats(pid: str, poly) -> dict:
    img = cv2.imread(str(SRGB / f"{pid}.png"))
    _, eroded, _, _, sample = hd.compute_mask_pixel_counts(img.shape, poly, hd.DEFAULT_MASK_ERODE_PX)
    px = img[sample]
    hsv = cv2.cvtColor(px.reshape(1, -1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    lab = cv2.cvtColor((px.astype(np.float32) / 255.0).reshape(1, -1, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3)
    hm, hsd = circ(hsv[:, 0])
    out = dict(sample_px=int(eroded), h_circ_mean=round(hm, 2), h_circ_sd=round(hsd, 2),
               h_median_plain=float(np.median(hsv[:, 0])))
    for k, i in (("s", 1), ("v", 2)):
        out[f"{k}_median"] = float(np.median(hsv[:, i]))
        out[f"{k}_iqr"] = iqr(hsv[:, i])
    for k, i in (("L", 0), ("a", 1), ("b", 2)):
        out[f"{k}_median"] = round(float(np.median(lab[:, i])), 2)
        out[f"{k}_iqr"] = round(iqr(lab[:, i]), 2)
    return out


def overlap_tables(rows: list[dict]) -> list[str]:
    by = {c: [r for r in rows if r["folder"] == c] for c in COLOURS}
    by = {c: v for c, v in by.items() if v}
    rng = {}
    for c, v in by.items():
        rng[c] = dict(arc=arc([r["h_circ_mean"] for r in v]),
                      **{k: (min(r[f"{k}_median"] for r in v), max(r[f"{k}_median"] for r in v))
                         for k in ("s", "v", "L", "a", "b")})

    def inside(r, b, keys):
        return all(rng[b][k][0] <= r[f"{k}_median"] <= rng[b][k][1] for k in keys)

    tests = [("S and V", lambda r, b: inside(r, b, ("s", "v"))),
             ("hue arc, S and V", lambda r, b: in_arc(r["h_circ_mean"], rng[b]["arc"]) and inside(r, b, ("s", "v"))),
             ("L*, a* and b*", lambda r, b: inside(r, b, ("L", "a", "b")))]
    md = []
    for title, f in tests:
        md += [f"**Inside the other colour's range on {title}** (row colour's photos inside the column colour's "
               "min-to-max range of per-photo medians; diagonal is n by construction)", "",
               "| photos of \\ inside range of | " + " | ".join(by) + " |", "|---|" + "---|" * len(by)]
        for a, va in by.items():
            md.append(f"| {a} (n={len(va)}) | " + " | ".join(
                str(sum(f(r, b) for r in va)) for b in by) + " |")
        md.append("")
    return md


def summary_table(rows: list[dict], colours: list[str], groups: dict) -> list[str]:
    md = ["| colour | photos | holds (groups) | hue circular mean, min to max arc | S median min / med / max | "
          "V median min / med / max | L* min / med / max | a* min / med / max | b* min / med / max |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c in colours:
        v = [r for r in rows if r["folder"] == c]
        if not v:
            md.append(f"| {c} | 0 | 0 | | | | | | |")
            continue
        st, ln = arc([r["h_circ_mean"] for r in v])
        cells = []
        for k in ("s", "v", "L", "a", "b"):
            x = [r[f"{k}_median"] for r in v]
            cells.append(f"{min(x):.0f} / {np.median(x):.0f} / {max(x):.0f}")
        md.append(f"| {c} | {len(v)} | {len({groups[r['photo_id']] for r in v})} | {st:.0f} to "
                  f"{(st + ln) % 180:.0f} (width {ln:.0f}) | " + " | ".join(cells) + " |")
    return md


def hollow_edge(c: str) -> str:
    """Outline colour of a hollow (flagged) marker: the hold colour, except white, which would vanish."""
    return "#8a8a8a" if c == "white" else STYLE[c][0]


def scatter(rows, path, title, flagged_hollow):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    for c in COLOURS:
        v = [r for r in rows if r["folder"] == c]
        if not v:
            continue
        fill, edge, m = STYLE[c]
        for hollow in (False, True):
            w = [r for r in v if bool(r["flag_mixed"]) == hollow]
            if not w:
                continue
            kw = dict(marker=m, s=64, linewidths=1.4, edgecolors=edge if not hollow else hollow_edge(c),
                      facecolors=fill if not hollow else "none",
                      label=c if not hollow else None, zorder=3)
            axes[0].scatter([r["h_circ_mean"] for r in w], [r["s_median"] for r in w], **kw)
            axes[1].scatter([r["s_median"] for r in w], [r["v_median"] for r in w], **kw)
    axes[0].set(xlim=(-3, 183), ylim=(-5, 262), xlabel="hue, circular mean (OpenCV 0-179; 0 and 180 meet)",
                ylabel="saturation, median (0-255)", title="Hue against saturation")
    axes[1].set(xlim=(-5, 262), ylim=(-5, 262), xlabel="saturation, median (0-255)",
                ylabel="value, median (0-255)", title="Value against saturation")
    for ax in axes:
        ax.grid(True, color="#dddddd", linewidth=0.6, zorder=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker=STYLE[c][2], linestyle="", markersize=8, markerfacecolor=STYLE[c][0],
                      markeredgecolor=STYLE[c][1], label=c) for c in COLOURS if any(r["folder"] == c for r in rows)]
    if flagged_hollow:
        handles.append(Line2D([], [], marker="o", linestyle="", markersize=8, markerfacecolor="none",
                              markeredgecolor="#555555", label="hollow: flagged mixed"))
    fig.legend(handles=handles, title="hold colour", loc="center right", frameon=False, fontsize=9)
    note = "hollow = flagged mixed (kept)" if flagged_hollow else "flagged photos removed"
    fig.suptitle(f"{title}: one point per rule-setting photo, sRGB, arm B mask eroded 5 px (unvalidated); {note}. "
                 "Black not shown (different camera, originals not available).", fontsize=9)
    fig.tight_layout(rect=(0, 0, 0.86, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def strips(rows, path, title):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    present = [c for c in COLOURS if any(r["folder"] == c for r in rows)]
    for ax, k, lab in ((axes[0], "s_median", "saturation, median (0-255)"), (axes[1], "v_median", "value, median (0-255)")):
        for i, c in enumerate(present):
            v = [r for r in rows if r["folder"] == c]
            fill, edge, m = STYLE[c]
            jitter = np.linspace(-0.18, 0.18, len(v)) if len(v) > 1 else [0.0]
            for j, r in zip(jitter, v):
                ax.scatter(i + j, r[k], marker=m, s=48, facecolors=fill if not r["flag_mixed"] else "none",
                           edgecolors=edge if not r["flag_mixed"] else hollow_edge(c), linewidths=1.4, zorder=3)
        ax.set_xticks(range(len(present)), present)
        ax.set(ylim=(-5, 262), ylabel=lab)
        ax.grid(True, axis="y", color="#dddddd", linewidth=0.6, zorder=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle(f"{title}: per-photo medians by colour; hollow = flagged mixed. Black not shown.", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    cm = json.loads((HERE / "central_masks.json").read_text())
    # --review <csv>: which review table to read (default: the assistant's earlier central_review.csv)
    review_path = Path(sys.argv[sys.argv.index("--review") + 1]) if "--review" in sys.argv else HERE / "central_review.csv"
    review = {r["photo_id"]: r for r in csv.DictReader(open(review_path))}
    split = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "split.csv"))}
    groups = {k: v["group_id"] for k, v in split.items()}
    rows = []
    for pid, rv in sorted(review.items()):
        assert split[pid]["set"] == "rule_setting", pid
        if rv["status"] != "usable":
            continue
        p = cm["photos"][pid]
        poly = [tuple(xy) for xy in p["detections"][p["selected"]]["polygon"]]
        rows.append(dict(photo_id=pid, folder=rv["folder"], group_id=groups[pid], flag_mixed=int(rv["flag_mixed"]),
                         provenance=rv["provenance"], **photo_stats(pid, poly)))
    with open(HERE / "colour_per_photo.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    main_rows = [r for r in rows if r["folder"] != "black"]
    black = [r for r in rows if r["folder"] == "black"]
    clean = [r for r in main_rows if not r["flag_mixed"]]
    excluded = [(k, v["exclusion_reason"]) for k, v in sorted(review.items()) if v["status"] != "usable"]
    md = ["# Stage 1 colour statistics, rule-setting photos only (generated by colour_stats.py)", "",
          "Descriptive only: **no cut-off, no classifier, no accuracy figure.** sRGB (from Display P3 via ICC, "
          "`convert_srgb_log.txt`). Sample: arm B's central mask (rule in `PROTOCOL.md` addendum A4) eroded by 5 px, "
          "an unvalidated placeholder. Unit: one photo (photos of one hold are not independent; hold counts given). "
          "Hue: circular mean of OpenCV H (0-179, 0 and 180 are the same hue); a range is the smallest arc covering "
          "the per-photo means. Per-photo values: `colour_per_photo.csv`.", "",
          f"Review table used: `{review_path.name}`.", "",
          f"Photos: {len(rows)} usable of {len(review)} rule-setting colour photos; {len(excluded)} excluded "
          "(listed at the end); flagged mixed (kept in A, removed in B): "
          f"{sum(r['flag_mixed'] for r in main_rows)} of {len(main_rows)} outside black.", "",
          "## A. All usable photos (black apart)", ""]
    md += summary_table(main_rows, COLOURS, groups) + [""] + overlap_tables(main_rows)
    md += ["Plots: `plots/scatter_all_usable.png` (flagged hollow), `plots/strips_all_usable.png`.", "",
           "## B. Flagged photos removed (black apart)", ""]
    md += summary_table(clean, COLOURS, groups) + [""] + overlap_tables(clean)
    md += ["Plots: `plots/scatter_flagged_removed.png`, `plots/strips_flagged_removed.png`.", "",
           "## Black: different camera, originals not available (re-exported JPGs; not pooled into any comparison)", "",
           "All usable:", ""] + summary_table(black, ["black"], groups) + ["", "Flagged removed:", ""]
    md += summary_table([r for r in black if not r["flag_mixed"]], ["black"], groups)
    md += ["", "## Per-photo spread inside the sample (medians over photos of the per-photo IQR)", "",
           "| colour | S IQR | V IQR | hue circular SD | L* IQR |", "|---|---|---|---|---|"]
    for c in COLOURS + ["black"]:
        v = [r for r in rows if r["folder"] == c]
        if v:
            md.append(f"| {c}{' (different camera, originals not available)' if c == 'black' else ''} | "
                      f"{np.median([r['s_iqr'] for r in v]):.0f} | {np.median([r['v_iqr'] for r in v]):.0f} | "
                      f"{np.median([r['h_circ_sd'] for r in v]):.1f} | {np.median([r['L_iqr'] for r in v]):.1f} |")
    md += ["", "## Excluded rule-setting photos", "", "| photo | reason |", "|---|---|"]
    md += [f"| {k} | {why} |" for k, why in excluded]
    (HERE / "plots").mkdir(exist_ok=True)
    scatter(main_rows, HERE / "plots/scatter_all_usable.png", "A. All usable", True)
    scatter(clean, HERE / "plots/scatter_flagged_removed.png", "B. Flagged removed", False)
    strips(main_rows, HERE / "plots/strips_all_usable.png", "A. All usable")
    strips(clean, HERE / "plots/strips_flagged_removed.png", "B. Flagged removed")
    (HERE / "colour_stats.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
