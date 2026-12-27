"""Plan step 6.3: compare each degraded copy with its own clip's baseline and with the re-encode control (D-069;
exploratory, not pre-registered).

Baseline = the original clip through the same frozen chain (part 2 of overnight job 4, same code, same pose run:
evaluation/body_measures_run/chain_results.json on branch body-measures-1226, copied here as baseline_chain.json).
Bands = the "similar" bands of app/config/noise_floor.json (branch app-overnight, read only; pose noise only).
The pause-count band is 0, which is not a usable threshold: only the raw difference is reported for it.

usage: python compare.py <baseline_json> <cond_results_dir> <noise_floor_json> <out_dir>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

CLIPS = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419"]
CONDS = ["reencode", "half_res", "darker_1stop", "blur", "half_fps", "crop85"]
MEASURES = [  # (id, getter, band key in noise_floor.json or None)
    ("calmer_share_of_known", lambda r: r["classifier"]["fraction_of_known"]["immobility"], "state_share_immobility"),
    ("calmer_seconds", lambda r: r["classifier"]["calmer_moments_s"], None),
    ("hip_speed_median", lambda r: r["speed_summary"]["median"], "pelvis_speed_median"),
    ("hip_speed_p90", lambda r: r["speed_summary"]["p90"], "pelvis_speed_p90"),
    ("pause_total_s", lambda r: r["plateaus"]["total_s"], "plateau_total_s"),
    ("pause_count", lambda r: r["plateaus"]["count"], "plateau_count"),
    ("tracked_share", lambda r: r["tracked_share"], None),
    ("unknown_share", lambda r: r["classifier"]["unknown_share"], "state_share_unknown"),
    # tracked_share is 1.0 in every run (a pose row exists for every frame), so it cannot show a change; this one
    # counts joint-frames the pose model observed (occlusion flag 'observed') over all joint-frames. No band.
    ("observed_joint_share", lambda r: r["occlusion_flag_counts"]["observed"] / sum(r["occlusion_flag_counts"].values()), None),
]


def main() -> None:
    base = json.loads(Path(sys.argv[1]).read_text())
    cdir = Path(sys.argv[2])
    nf = json.loads(Path(sys.argv[3]).read_text())
    out = Path(sys.argv[4])
    bands = {k: v.get("similar_band") for k, v in nf["measures"].items()}
    res = {}
    for f in sorted(cdir.glob("*__*.json")):
        cond, clip = f.stem.split("__")
        res[(cond, clip)] = json.loads(f.read_text())[clip]
    rows, missing = [], []
    for clip in CLIPS:
        for cond in CONDS:
            r = res.get((cond, clip))
            if r is None:
                missing.append(f"{clip} {cond}")
                continue
            ctrl = res.get(("reencode", clip))
            for mid, get, bk in MEASURES:
                b, v = get(base[clip]), get(r)
                c = get(ctrl) if ctrl is not None else None
                band = bands.get(bk) if bk else None
                d = None if (b is None or v is None) else v - b
                dc = None if (c is None or v is None or cond == "reencode") else v - c
                note = ""
                if mid == "pause_count":
                    note = "band is 0: not a usable threshold, raw difference only"
                    band_txt, within, within_c = "0 (not used)", "", ""
                elif band is None:
                    band_txt, within, within_c = "none", "", ""
                else:
                    band_txt = band
                    within = "" if d is None else ("yes" if abs(d) <= band else "no")
                    within_c = "" if dc is None else ("yes" if abs(dc) <= band else "no")
                rows.append({"clip": clip, "condition": cond, "measure": mid, "baseline": b, "copy": v,
                             "diff_vs_baseline": d, "diff_vs_reencode_control": dc, "band": band_txt,
                             "within_band_vs_baseline": within, "within_band_vs_control": within_c,
                             "frames_copy": r["n_frames"], "frames_baseline": base[clip]["n_frames"], "note": note})
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "robustness_comparison.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    # count table: per condition and measure, how many of the clips run are outside the band
    summ = []
    for cond in CONDS:
        for mid, _g, bk in MEASURES:
            rr = [r for r in rows if r["condition"] == cond and r["measure"] == mid]
            if not rr:
                continue
            ds = [r["diff_vs_baseline"] for r in rr if r["diff_vs_baseline"] is not None]
            summ.append({"condition": cond, "measure": mid, "n_clips": len(rr),
                         "n_outside_band_vs_baseline": sum(r["within_band_vs_baseline"] == "no" for r in rr),
                         "n_outside_band_vs_control": sum(r["within_band_vs_control"] == "no" for r in rr),
                         "band": rr[0]["band"], "diff_min": min(ds) if ds else None, "diff_max": max(ds) if ds else None})
    with open(out / "robustness_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    (out / "not_run.txt").write_text("\n".join(missing) + ("\n" if missing else "none\n"))
    print("rows", len(rows), "missing", missing)


if __name__ == "__main__":
    main()
