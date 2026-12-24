"""Ego-Exo4D whole-take run (D-061): write the take-NAME list of a uid file (the CSF folders are named by take name).

Usage: python3 -I make_lists.py --meta ~/lab22-data/run/takes_meta.csv --uids ~/lab22-data/run/trial_uids.txt --out ~/lab22-data/run/trial_names.txt
Private output (mode 600, outside the repo). Prints a count only.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--meta", required=True)
ap.add_argument("--uids", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
by = {r["take_uid"]: r["take_name"] for r in csv.DictReader(open(Path(a.meta).expanduser(), newline=""))}
uids = open(Path(a.uids).expanduser()).read().split()
if any(u not in by for u in uids):
    raise SystemExit("a uid is not in the meta file")
private.write_private(a.out, "".join(by[u] + "\n" for u in uids))
print(f"wrote {len(uids)} take names")
