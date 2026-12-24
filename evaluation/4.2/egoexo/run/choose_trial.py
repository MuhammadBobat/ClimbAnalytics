"""Ego-Exo4D whole-take run, task 4 (D-061): the trial batch, chosen by a fixed rule and seed written down BEFORE running.

Usage: python3 -I choose_trial.py <private dir with takes_meta.csv, e.g. ~/lab22-data/run>

Rule (no literature source; engineering choice so that every group is in the trial and the pick does not depend on the
Python version): within each proficiency group, rank the takes by sha256("<SEED>:<take_uid>") and take the first PER_GROUP.
SEED = 20261224 and PER_GROUP = 8 (32 takes, 'about 30'). The seed and the rule are fixed here and in D-061, committed before
the script is run on the metadata. Writes trial_uids.txt (lab22 --uid-file format) and trial_meta.csv (private, mode 600).
Prints counts only.
"""
import csv
import hashlib
import io
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

SEED = 20261224
PER_GROUP = 8
LEVELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]


def rank_key(uid: str) -> str:
    return hashlib.sha256(f"{SEED}:{uid}".encode()).hexdigest()


def choose(rows: list[dict]) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        by[r["group"]].append(r)
    out = []
    for g in LEVELS:
        out += sorted(by[g], key=lambda r: rank_key(r["take_uid"]))[:PER_GROUP]
    return sorted(out, key=lambda r: r["take_uid"])


def main(argv):
    d = private.private_dir(argv[1])
    rows = list(csv.DictReader(open(d / "takes_meta.csv", newline="")))
    sel = choose(rows)
    print("trial takes:", len(sel), "| per group:", dict(Counter(r["group"] for r in sel)),
          "| distinct climbers:", len({r["climber"] for r in sel}),
          "| climbers per group:", {g: len({r["climber"] for r in sel if r["group"] == g}) for g in LEVELS})
    dur = [float(r["duration_sec"]) for r in sel]
    print(f"duration s: min {min(dur):.1f}, median {sorted(dur)[len(dur)//2]:.1f}, max {max(dur):.1f}, sum {sum(dur):.0f}")
    private.write_private(d / "trial_uids.txt", "".join(r["take_uid"] + "\n" for r in sel))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(sel)
    private.write_private(d / "trial_meta.csv", buf.getvalue())
    print("wrote trial_uids.txt and trial_meta.csv (private, mode 600)")


if __name__ == "__main__":
    main(sys.argv)
