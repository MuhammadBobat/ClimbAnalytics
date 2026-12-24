"""Ego-Exo4D whole-take run (D-061): the list actually run in the trial = the 32 seeded takes + the REFERENCE take.

Usage: python3 -I make_trial_run_list.py <private dir, e.g. ~/lab22-data/run> <reference uid file (first line), e.g. ~/lab22-data/check_takes.txt>
The reference take is one take already processed on the laptop with the D-050 configuration (the step-3 check take, whole cam03 take,
keypoints in ~/lab22-data/exp/pose/A_vit/); it is re-run on the CSF for gate check (b). The seeded list (trial_uids.txt) is NOT changed.
Writes trial_run_uids.txt, trial_names.txt (take names) and reference_name.txt (private, mode 600). Prints counts only.
"""
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

d = private.private_dir(sys.argv[1])
ref = open(os.path.expanduser(sys.argv[2])).read().split()[0]
meta = {r["take_uid"]: r for r in csv.DictReader(open(d / "takes_meta.csv", newline=""))}
seeded = open(d / "trial_uids.txt").read().split()
if ref not in meta:
    raise SystemExit("the reference take is not in the 721")
run = seeded + ([] if ref in seeded else [ref])
private.write_private(d / "trial_run_uids.txt", "".join(u + "\n" for u in run))
private.write_private(d / "trial_names.txt", "".join(meta[u]["take_name"] + "\n" for u in run))
private.write_private(d / "reference_name.txt", meta[ref]["take_name"] + "\n")
print(f"seeded takes {len(seeded)}; reference take already among them: {ref in seeded}; trial run list {len(run)} takes")
