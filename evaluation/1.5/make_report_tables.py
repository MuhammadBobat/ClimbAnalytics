"""E1: build tables.md (every number in REPORT.md comes from here; exploratory, post hoc, not pre-registered)."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

H = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(H / "ledger.csv")))
by = defaultdict(dict)
for r in rows:
    by[(r["detector"], r["rule"])][r["take"]] = r
dets = sorted({d for d, _ in by})
fam = lambda rule: rule.split()[0]  # noqa: E731
f = lambda x, n=3: f"{float(x):.{n}f}"  # noqa: E731


def crit(tk):
    u, m = tk["uniandes"], tk["minnesota"]
    return dict(
        u_gap=int(u["gaps_over_20"]) == 0, u_sw=int(u["switch_flags"]) == 0, u_seat=int(u["seated_frames"]) == 0,
        m_gap=int(m["gaps_over_20"]) == 0, m_sw=int(m["switch_flags"]) == 0, m_seat=int(m["seated_frames"]) == 0)


def cov(tk): return (float(tk["uniandes"]["coverage"]) + float(tk["minnesota"]["coverage"])) / 2
def ms(tk): return (float(tk["uniandes"]["det_ms"]) + float(tk["minnesota"]["det_ms"])) / 2


out = []
n_all = len(by)
strict = [k for k, tk in by.items() if all(crit(tk).values())]
ruleB = [k for k, tk in by.items() if all(crit(tk)[c] for c in ("u_gap", "u_sw", "u_seat", "m_gap", "m_sw"))]
out.append("## Counts\n")
out.append(f"- Stage A: {len(dets)} detector configs x {n_all // len(dets)} tracking-rule settings = {n_all} combinations "
           f"(each scored on both takes).")
out.append(f"- Pre-registered pass mark (all three criteria, both takes): **{len(strict)} of {n_all} pass.**")
out.append(f"- Post hoc relaxed mark (criteria 1-3 on Uniandes; criteria 1-2 on Minnesota, see report): {len(ruleB)} of {n_all} pass.\n")

# criteria failure counts
cnt = Counter()
for k, tk in by.items():
    c = crit(tk)
    for name, ok in c.items():
        if not ok:
            cnt[name] += 1
out.append("Combinations failing each criterion (a combination can fail several): " +
           ", ".join(f"{k}={v}" for k, v in sorted(cnt.items())) + "\n")
fc = defaultdict(lambda: [0, 0])
for k, tk in by.items():
    fc[fam(k[1])][0] += 1
    fc[fam(k[1])][1] += int(all(crit(tk)[c] for c in ("u_gap", "u_sw", "u_seat", "m_gap", "m_sw")))
out.append("Post hoc relaxed passers by tracking-rule family (T0 legacy, T1 gated lock, T2 ByteTrack): " +
           ", ".join(f"{k}: {v[1]} of {v[0]}" for k, v in sorted(fc.items())) + "\n")

# pre-stated fallback top 8
def ncrit(tk):
    c = crit(tk)
    return sum(all(c[x] for x in grp) for grp in (("u_gap", "m_gap"), ("u_sw", "m_sw"), ("u_seat", "m_seat")))
fb = sorted(by, key=lambda k: (-ncrit(by[k]), -cov(by[k]), ms(by[k])))
out.append("## Pre-stated fallback ranking (criteria passed, then coverage, then run time): top 6\n")
out.append("| detector | rule | criteria passed | cov Uniandes | cov Minnesota | Uniandes seated frames | Minnesota seated frames | det ms |\n|---|---|---|---|---|---|---|---|")
for k in fb[:6]:
    tk = by[k]
    out.append(f"| {k[0]} | {k[1]} | {ncrit(tk)} | {f(tk['uniandes']['coverage'])} | {f(tk['minnesota']['coverage'])} | "
               f"{tk['uniandes']['seated_frames']} | {tk['minnesota']['seated_frames']} | {f(ms(tk),1)} |")

# per detector: best relaxed passer or reason
out.append("\n## One line per detector config (post hoc relaxed mark)\n")
out.append("| detector | best relaxed passer (mean coverage / det ms) | if none: best candidate by mean coverage with the Uniandes seated criterion met, and what failed |\n|---|---|---|")
for d in dets:
    ks = [k for k in by if k[0] == d]
    ok = [k for k in ks if k in set(ruleB)]
    if ok:
        k = max(ok, key=lambda k: (cov(by[k]), -ms(by[k])))
        out.append(f"| {d} | PASS: {k[1]} ({f(cov(by[k]))} / {f(ms(by[k]),1)} ms) | |")
    else:
        cand = [k for k in ks if crit(by[k])["u_seat"]] or ks
        k = max(cand, key=lambda k: cov(by[k]))
        tk = by[k]
        why = []
        for t in ("uniandes", "minnesota"):
            r = tk[t]
            if int(r["gaps_over_20"]):
                why.append(f"{t[:3]} {r['gaps_over_20']} gaps>20 (longest {r['longest_gap']})")
            if int(r["switch_flags"]):
                why.append(f"{t[:3]} {r['switch_flags']} switch flags")
            if t == "uniandes" and int(r["seated_frames"]):
                why.append(f"uni {r['seated_frames']} seated frames")
        out.append(f"| {d} | none | {k[1]} (cov {f(cov(tk))}): {'; '.join(why)} |")

# stage B
sb = list(csv.DictReader(open(H / "stageB.csv")))
out.append("\n## Stage B (pose on the tracked boxes; both takes; window frames)\n")
out.append("| run | take | tracked share | longest gap | gaps>20 | switch flags | seated frames | trunk presence | jitter median | jitter p95 | pose ms |\n|---|---|---|---|---|---|---|---|---|---|---|")
for r in sb:
    out.append(f"| {r['run']} | {r['take']} | {f(r['coverage'])} | {r['longest_gap']} | {r['gaps_over_20']} | {r['switch_flags']} | "
               f"{r['seated_frames']} | {f(r['trunk_presence'])} | {f(r['jitter_median'],4)} | {f(r['jitter_p95'],4)} | {f(r['pose_ms'],1)} |")
ocs = [H / "own_clips_OWN_A_vitpose.csv", H / "own_clips_OWN_A_vitpose_sk.csv"]
if all(p.exists() for p in ocs):
    out.append("\n## Own clips (whole clip = window; current = validation/output_full_lock1)\n")
    rr = []
    for i, p in enumerate(ocs):
        rr += [r for r in csv.DictReader(open(p)) if i == 0 or r["combination"] != "current"]
    rr.sort(key=lambda r: r["clip"])
    out.append("| clip | combination | frames | tracked share | longest gap | gaps>20 | switch flags | trunk presence | jitter median | jitter p95 |\n|---|---|---|---|---|---|---|---|---|---|")
    for r in rr:
        out.append(f"| {r['clip']} | {r['combination']} | {r['window_frames']} | {f(r['coverage'])} | {r['longest_gap']} | {r['gaps_over_20']} | "
                   f"{r['switch_flags']} | {f(r['trunk_presence'])} | {f(r['jitter_median'],4)} | {f(r['jitter_p95'],4)} |")
cl = []
for t in ("uniandes", "minnesota"):
    cl.append(f"- clusters_{t}.csv: {sum(1 for _ in open(H / f'clusters_{t}.csv')) - 1} cluster(s)")
out.append("\n## Clusters\n" + "\n".join(cl))
(H / "tables.md").write_text("\n".join(out) + "\n")
print("tables.md written")
