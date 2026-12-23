"""Synthetic checks of e1lib.metrics and the lock replay (run before any real result is used)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import e1lib
from e1lib import Box, Rule, replay_lock, metrics, find_clusters
from person_lock import LockParams, LockState, select_climber_box


def mk(cx, cy, h=100, c=0.9):
    return Box(cx - h / 4, cy - h / 2, h / 2, h, c)

# metrics: window 0..99, tracked 0-9, gap 10-39 (30), tracked 40-79, gap 80-89 (10), tracked 90-99, jump at 60
tr = [None] * 100
for f in list(range(0, 10)) + list(range(40, 80)) + list(range(90, 100)):
    tr[f] = mk(100 + f, 200)
tr[60] = mk(500, 200)   # one outlier => 2 flags (jump out, jump back)
m = metrics(tr, None, [], window=(0, 99))
assert m["longest_gap"] == 30 and m["gaps_over_20"] == 1 and m["tracked"] == 60, m
assert m["switch_flags"] == 2, m
# the lock replay with acq=conf equals person_lock.select_climber_box on random-ish boxes
import random
random.seed(1)
frames = [[mk(random.uniform(0, 800), random.uniform(0, 400), random.uniform(60, 200), random.uniform(0.05, 0.99))
           for _ in range(random.randint(0, 4))] for _ in range(300)]
for p in [dict(), dict(gate_g0=0.25, size_s=1.75, conf_rescue=0.1), dict(gate_g0=0.5, release_n=30, conf_rescue=0.1)]:
    lp = LockParams(conf_main=0.5, **p)
    st, ref = LockState(), []
    for fb in frames:
        b, st, _ = select_climber_box(fb, st, lp)
        ref.append(b)
    rule = Rule(conf_main=0.5, conf_rescue=p.get("conf_rescue"), g0=p.get("gate_g0"), size_s=p.get("size_s"),
                release_n=p.get("release_n"))
    mine = replay_lock(frames, rule)
    assert [x for x in ref] == [x for x in mine], p
# cluster: a stationary box in 150 frames outside the window, found; a moving one not
pool = [(f, mk(100, 300, 80)) for f in range(0, 150)] + [(f, mk(50 + 4 * f, 200)) for f in range(0, 150)]
cl = find_clusters(pool, "uniandes")
assert len(cl) == 1 and abs(cl[0]["cx"] - 100) < 1, cl
print("all e1lib checks passed")
