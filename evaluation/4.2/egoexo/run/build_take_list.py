"""Ego-Exo4D whole-take run, task 1 (D-061): the list of the labelled LosAndes_V#_R# takes.

Usage: python3 -I build_take_list.py <metadata dir, e.g. ~/lab22-data/egoexo4d> <private output dir, e.g. ~/lab22-data/run>

Rule (the family of D-037 step 3, candidate (a); no new choice): parent_task_name == "Rock Climbing", task_name family
LosAndes_V#_R# (digit runs -> "#"), a train or val proficiency_demonstrator record exists for the take, cam03 is a key of
take["frame_aligned_videos"], and the take is not dropped. Expected: 721 takes, 31 climbers (Novice 6, Early Expert 8,
Intermediate Expert 11, Late Expert 6). Any other count stops the script (nothing is written).

Writes, outside the repo (folder 700, files 600):
  takes_721.txt   one take_uid per line (the format `lab22 download --uid-file` takes)
  takes_meta.csv  take_uid,take_name,climber,group,split,duration_sec   (private; never copied into the repo or a report)
Prints COUNTS only: no take, climber or capture identifiers.
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

LEVELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]
EXPECT_TAKES = 721
EXPECT_CLIMBERS = {"Novice": 6, "Early Expert": 8, "Intermediate Expert": 11, "Late Expert": 6}


def build(meta_dir: Path):
    takes = json.load(open(meta_dir / "takes.json"))
    lab = {}
    for sp in ("train", "val"):
        for a in json.load(open(meta_dir / f"annotations/proficiency_demonstrator_{sp}.json"))["annotations"]:
            lab[a["take_uid"]] = (a["proficiency_score"], str(a["origin_participant_id"]), sp)
    fam = lambda n: re.sub(r"\d+", "#", n)
    rows = []
    for t in takes:
        if (t["parent_task_name"] == "Rock Climbing" and fam(t["task_name"]) == "LosAndes_V#_R#"
                and t["take_uid"] in lab and "cam03" in t["frame_aligned_videos"] and not t.get("is_dropped")):
            g, c, sp = lab[t["take_uid"]]
            rows.append((t["take_uid"], t["take_name"], c, g, sp, t["duration_sec"]))
    rows.sort()
    return rows


def main(argv):
    meta_dir = Path(os.path.expanduser(argv[1]))
    out = private.private_dir(argv[2])
    rows = build(meta_dir)
    per_group = Counter(r[3] for r in rows)
    climbers = defaultdict(set)
    multi = defaultdict(set)
    for r in rows:
        climbers[r[3]].add(r[2])
        multi[r[2]].add(r[3])
    n_climbers = {g: len(climbers[g]) for g in LEVELS}
    print("takes:", len(rows), "| unique take uids:", len({r[0] for r in rows}), "| unique take names:", len({r[1] for r in rows}))
    print("takes per group:", {g: per_group[g] for g in LEVELS})
    print("climbers per group:", n_climbers, "| total:", len({r[2] for r in rows}))
    print("climbers with more than one group label:", sum(1 for v in multi.values() if len(v) > 1))
    print("split counts:", dict(Counter(r[4] for r in rows)))
    d = [r[5] for r in rows]
    print(f"duration s: min {min(d):.1f}, median {sorted(d)[len(d)//2]:.1f}, max {max(d):.1f}, sum {sum(d):.0f}")
    if len(rows) != EXPECT_TAKES or n_climbers != EXPECT_CLIMBERS or any(len(v) > 1 for v in multi.values()):
        raise SystemExit(f"STOP: counts differ from the expected {EXPECT_TAKES} takes / {EXPECT_CLIMBERS}; nothing written")
    private.write_private(out / "takes_721.txt", "".join(r[0] + "\n" for r in rows))
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["take_uid", "take_name", "climber", "group", "split", "duration_sec"])
    w.writerows(rows)
    private.write_private(out / "takes_meta.csv", buf.getvalue())
    print("wrote takes_721.txt and takes_meta.csv (private, mode 600)")


if __name__ == "__main__":
    main(sys.argv)
