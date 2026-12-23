"""
E1 stage A evaluation (exploratory, post hoc, not pre-registered): for every finished detector cache, find the
seated-person clusters (pooled, outside the window only), replay every tracking rule and write
  ledger.csv        one row per (detector, rule, take): metrics
  combos.csv        one row per (detector, rule): both takes, pass/fail by the PLAN.md pass mark, failure reasons
  clusters_<take>.csv  cluster stats (numbers only)
Resumable: results are appended per detector and a detector already in ledger.csv is skipped.
Run with e1-detectors python.
"""
import csv
import itertools
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e1lib as L  # noqa: E402

TAKES = ["uniandes", "minnesota"]
FIELDS = ["detector", "rule", "take", "window_frames", "tracked", "coverage", "longest_gap", "gaps_over_20",
          "switch_flags", "seated_frames", "n_clusters", "det_ms"]


def rules():
    out = []
    for cm in (0.25, 0.5):
        for acq in ("conf", "tall"):
            out.append((f"T0 legacy cm={cm} acq={acq}", "T0", L.Rule(conf_main=cm, acq=acq)))
    for cm, g0, resc, rel, acq in itertools.product((0.25, 0.5), (0.25, 0.5, 1.0), (None, 0.1), (None, 30, 90),
                                                      ("conf", "tall")):
        out.append((f"T1 gated cm={cm} g0={g0} s=1.75 c={resc} N={rel} acq={acq}", "T1",
                    L.Rule(conf_main=cm, conf_rescue=resc, g0=g0, size_s=1.75, release_n=rel, acq=acq)))
    return out


def bt_rules():
    return [(f"T2 bytetrack high={h} buf={b} acq={a}", dict(high=h, buffer=b, acq=a))
            for h, b, a in itertools.product((0.25, 0.5), (30, 90), ("conf", "tall"))]


def done_detectors():
    p = HERE / "ledger.csv"
    return {r["detector"] for r in csv.DictReader(open(p))} if p.exists() else set()


def main():
    cache = L.EXP / "cache"
    dets = sorted(d.name for d in cache.iterdir()
                  if all((d / f"{t}.done").exists() for t in TAKES))
    only = sys.argv[1:]
    if only:
        dets = [d for d in dets if d in only]
    # pooled boxes outside the window, from every finished detector (cluster does not depend on the judged detector)
    data = {d: {t: L.load_cache(cache / d / f"{t}.csv", L.N_FRAMES[t]) for t in TAKES} for d in dets}
    clusters = {}
    for t in TAKES:
        pooled = [(f, b) for d in dets for f, bs in enumerate(data[d][t]) for b in bs]
        clusters[t] = L.find_clusters(pooled, t)
        with open(HERE / f"clusters_{t}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["cx", "cy", "median_h", "median_w", "frames", "boxes", "n_detectors_pooled"])
            for c in clusters[t]:
                w.writerow([f"{c['cx']:.1f}", f"{c['cy']:.1f}", f"{c['h']:.1f}", f"{c['w']:.1f}", c["n_frames"],
                            c["n_boxes"], len(dets)])
        print(t, "clusters:", len(clusters[t]), flush=True)
    done = done_detectors()
    new = not (HERE / "ledger.csv").exists()
    lf = open(HERE / "ledger.csv", "a", newline="")
    w = csv.DictWriter(lf, FIELDS)
    if new:
        w.writeheader()
    for d in dets:
        if d in done:
            continue
        t0 = time.time()
        ms = {t: L.load_ms(cache / d / f"{t}.ms.csv") for t in TAKES}
        for label, fam, rule in rules():
            for t in TAKES:
                tr = L.replay_lock(data[d][t], rule)
                m = L.metrics(tr, t, clusters[t])
                w.writerow(dict(detector=d, rule=label, take=t, det_ms=f"{ms[t]:.1f}", **m))
        for label, kw in bt_rules():
            for t in TAKES:
                tr = L.replay_bytetrack(data[d][t], **kw)
                m = L.metrics(tr, t, clusters[t])
                w.writerow(dict(detector=d, rule=label, take=t, det_ms=f"{ms[t]:.1f}", **m))
        lf.flush()
        print(d, f"{time.time() - t0:.0f}s", flush=True)
    lf.close()
    summarise()


def summarise():
    rows = list(csv.DictReader(open(HERE / "ledger.csv")))
    by = {}
    for r in rows:
        by.setdefault((r["detector"], r["rule"]), {})[r["take"]] = r
    out = []
    for (d, rule), tk in by.items():
        if len(tk) < 2:
            continue
        reasons = []
        for t, r in tk.items():
            if int(r["gaps_over_20"]) > 0:
                reasons.append(f"{t}: {r['gaps_over_20']} gaps>20 (longest {r['longest_gap']})")
            if int(r["switch_flags"]) > 0:
                reasons.append(f"{t}: {r['switch_flags']} switch flags")
            if int(r["seated_frames"]) > 0:
                reasons.append(f"{t}: {r['seated_frames']} frames in seated cluster")
        cov = sum(float(r["coverage"]) for r in tk.values()) / 2
        ms = sum(float(r["det_ms"]) for r in tk.values()) / 2
        n_ok = 3 - len({x.split(": ")[1].split(" ")[1] if False else (0 if "gaps" in x else 1 if "switch" in x else 2) for x in reasons})
        out.append(dict(detector=d, rule=rule, passes=int(not reasons), criteria_passed=n_ok,
                        mean_coverage=f"{cov:.4f}", det_ms=f"{ms:.1f}",
                        cov_uniandes=f"{float(tk['uniandes']['coverage']):.4f}", cov_minnesota=f"{float(tk['minnesota']['coverage']):.4f}",
                        reasons="; ".join(reasons)))
    out.sort(key=lambda r: (-r["passes"], -r["criteria_passed"], -float(r["mean_coverage"]), float(r["det_ms"])))
    with open(HERE / "combos.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    print("combos:", len(out), "pass:", sum(r["passes"] for r in out), flush=True)


if __name__ == "__main__":
    main()
