"""Ego-Exo4D step 3 (D-037): write the private two-take list for the author's viewing check.

Usage: python3 -I check_takes_step3.py <data dir> <output file>

Rule (fixed by the author on 2026-12-23, before running):
 (a) the first labelled LosAndes_V#_R# take, in sorted take_uid order, that has at least one exo camera;
 (b) the first Minnesota_VE_Casual take, in sorted take_uid order, that has at least one exo camera.
Labelled = a train or val proficiency_demonstrator record exists for the take and the take is in takes.json.
Exo cameras = keys cam<digits> or gp<digits> of take["frame_aligned_videos"] (as in counts_step2.py).
The file holds two take uids, one per line (mode 600). Nothing identifying is printed: only the line count,
the family names and the label of take (a).
"""
import json, os, re, sys

# A traceback can quote a dictionary key (an identifier); print only the error type instead.
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)

D = os.path.expanduser(sys.argv[1])
OUT = os.path.expanduser(sys.argv[2])
EXO = re.compile(r"^(cam|gp)\d+$")
fam = lambda n: re.sub(r"\d+", "#", n)

# Guard: the file holds take uids. It must never be written inside the repository, nor under Desktop, Documents
# or Library/Mobile Documents (folders that may be synced to iCloud).
_repo = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
_home = os.path.expanduser("~")
_blocked = [_repo] + [os.path.realpath(os.path.join(_home, x)) for x in ("Desktop", "Documents", "Library/Mobile Documents")]
if any(os.path.realpath(OUT) == b_ or os.path.realpath(OUT).startswith(b_ + os.sep) for b_ in _blocked):
    raise SystemExit("refusing to write: the output file is in the repository or in a synced folder")

takes = json.load(open(os.path.join(D, "takes.json")))
label = {}
for sp in ("train", "val"):
    for a in json.load(open(os.path.join(D, f"annotations/proficiency_demonstrator_{sp}.json")))["annotations"]:
        label[a["take_uid"]] = a["proficiency_score"]


def has_exo(t):
    return any(EXO.match(k) for k in t["frame_aligned_videos"])


cand_a = sorted(t["take_uid"] for t in takes if t["parent_task_name"] == "Rock Climbing"
                and fam(t["task_name"]) == "LosAndes_V#_R#" and t["take_uid"] in label and has_exo(t))
cand_b = sorted(t["take_uid"] for t in takes if t["parent_task_name"] == "Rock Climbing"
                and fam(t["task_name"]) == "Minnesota_VE_Casual" and has_exo(t))
a, b = cand_a[0], cand_b[0]
fd = os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(a + "\n" + b + "\n")
with open(OUT) as f:
    n = sum(1 for _ in f)
print("lines in file:", n)
print("families: (a) LosAndes_V#_R#, (b) Minnesota_VE_Casual")
print("label of take (a):", label[a])
print("candidates: (a)", len(cand_a), "(b)", len(cand_b))
