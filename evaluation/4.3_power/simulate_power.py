"""
Step 4.3 power simulation (exploratory; synthetic; no footage, no labels). Climber-level values, group sizes 6, 8, 11, 6 (D-037 matched labelled climbers:
Novice, Early Expert, Intermediate Expert, Late Expert), two-sided tests at alpha 0.05: Kruskal-Wallis and Spearman rank correlation with the ordered level
(the two tests of validation/known_groups_eval.py). Effect: group means rise linearly by `step` SD per level (so Novice to Late Expert = 3 steps), SD 1 within a
group, normal or heavy-tailed (t with 3 df, scaled to SD 1). 20,000 simulations per cell, seed 20261224. Also a "one group shifted" scenario (Late Expert only).
  ~/venvs/climbanalytics-np232/bin/python simulate_power.py
"""
import csv
import numpy as np
from scipy import stats

SIZES = [6, 8, 11, 6]
STEPS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]
NSIM = 20000
rng = np.random.default_rng(20261224)
lv = np.repeat(np.arange(4), SIZES)


def draw(kind, n):
    if kind == "normal":
        return rng.normal(size=n)
    return rng.standard_t(3, size=n) / np.sqrt(3.0)   # t3 has variance 3


rows = []
for dist in ("normal", "t3"):
    for scen in ("linear_trend", "late_expert_only"):
        for step in STEPS:
            mu = (lv * step) if scen == "linear_trend" else np.where(lv == 3, 3 * step, 0.0)
            kw = sp = 0
            for _ in range(NSIM):
                x = mu + draw(dist, len(lv))
                if stats.kruskal(*[x[lv == k] for k in range(4)]).pvalue < 0.05:
                    kw += 1
                if stats.spearmanr(lv, x).pvalue < 0.05:
                    sp += 1
            rows.append(dict(distribution=dist, scenario=scen, step_sd_per_level=step, total_shift_sd=3 * step,
                             power_kruskal=kw / NSIM, power_spearman=sp / NSIM, n_sims=NSIM, sizes="6/8/11/6"))
            print(rows[-1], flush=True)
with open("power.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
    for r in rows:
        w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
