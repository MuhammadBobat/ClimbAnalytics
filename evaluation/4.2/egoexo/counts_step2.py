"""Ego-Exo4D step 2 counts (D-037): Rock Climbing task-name families, labels, climbers, cameras.

Usage: python3 -I counts_step2.py <data dir>      (read in place; nothing is copied)

Prints and writes COUNTS ONLY: no take uids, participant ids, capture ids or rows. The only strings written
are category values: task names, university names, family names, label names, split names, camera-count
values and the values of a few low-cardinality take fields.

Assumption (author's instruction, 2026-12-23; the paper's sections 8.8 and 8.9, not verified here):
all takes with parent_task_name == "Rock Climbing" are treated as bouldering.

Family rule (fixed here, D-037): family = task_name with every run of digits replaced by "#"; the university
is kept as a second key because the plain name "Rock Climbing" occurs in two universities.
Exo cameras of a take = keys of take["frame_aligned_videos"] named cam<digits> or gp<digits> (aria*, collage
and best_exo are not exo cameras). Cross-check: non-ego entries of take["capture"]["cameras"].
Climber key = origin_participant_id of the proficiency records.
"""
import csv, hashlib, json, os, re, statistics, subprocess, sys
from collections import Counter, defaultdict
from datetime import date

# A traceback can quote a dictionary key (an identifier); print only the error type instead.
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)

D = os.path.expanduser(sys.argv[1])
HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = ["takes.json", "participants.json", "annotations/splits.json",
          "annotations/proficiency_demonstrator_train.json", "annotations/proficiency_demonstrator_val.json"]
EXO = re.compile(r"^(cam|gp)\d+$")
LOWCARD = ["is_dropped", "validated", "is_narrated", "best_exo", "has_trimmed_vrs", "has_trimmed_trajectory", "has_trimmed_eye_gaze"]


def sha(p):
    h = hashlib.sha256()
    with open(os.path.join(D, p), "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_commit():
    try:
        root = subprocess.check_output(["git", "-C", HERE, "rev-parse", "--show-toplevel"], text=True).strip()
        c = subprocess.check_output(["git", "-C", root, "rev-parse", "--short", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", root, "status", "--porcelain", "--", os.path.join(HERE, "counts_step2.py")], text=True).strip()
        return c + (" (this script not yet committed)" if dirty else "")
    except Exception:
        return "not recorded"


def header():
    h = ["# script: evaluation/4.2/egoexo/counts_step2.py", f"# git commit: {git_commit()}", "# release: v2",
         f"# date: {date.today().isoformat()}"]
    h += [f"# sha256 {p}: {HASH[p]}" for p in INPUTS]
    h.append("# assumption: all Rock Climbing treated as bouldering (author, from the paper's sections 8.8 and 8.9; not verified here)")
    return h


ID_COLUMN = re.compile(r"(^|_)(id|uid|ids|uids)(_|$)", re.I)
UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def id_guard(cols, rows):
    """Refuse to write a CSV that has an id-like column name or a cell equal to a real identifier or a UUID."""
    if any(ID_COLUMN.search(c) for c in cols):
        raise SystemExit("refusing to write: id-like column name")
    for r in rows:
        for v in r:
            if isinstance(v, str) and (v in IDSET or UUID_RE.search(v)):
                raise SystemExit("refusing to write: a cell holds an identifier (value not printed)")


def write(name, cols, rows):
    id_guard(cols, rows)
    with open(os.path.join(HERE, name), "w", newline="") as f:
        for line in header():
            f.write(line + "\n")
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    print(f"wrote {name} ({len(rows)} rows)")


def family(name):
    return re.sub(r"\d+", "#", name)


HASH = {p: sha(p) for p in INPUTS}
takes = json.load(open(os.path.join(D, "takes.json")))
parts = json.load(open(os.path.join(D, "participants.json")))
splits = json.load(open(os.path.join(D, "annotations/splits.json")))["take_uid_to_split"]
prof = {}
for sp in ("train", "val"):
    prof[sp] = json.load(open(os.path.join(D, f"annotations/proficiency_demonstrator_{sp}.json")))["annotations"]

IDSET = set()
for t in takes:
    IDSET.update(str(t[k]) for k in ("take_uid", "capture_uid", "take_name", "capture_name", "origin_id") if t.get(k))
IDSET.update(str(p_["origin_participant_id"]) for p_ in parts)
for sp_ in prof.values():
    for a_ in sp_:
        IDSET.update((a_["take_uid"], str(a_["origin_participant_id"])))
climb = [t for t in takes if t["parent_task_name"] == "Rock Climbing"]
fam_of = lambda t: (family(t["task_name"]), t["university_name"])
FAMS = sorted({fam_of(t) for t in climb})
by_uid = {t["take_uid"]: t for t in climb}

print("== grouping rule: family = task_name with digit runs replaced by '#', keyed with university_name")
names = defaultdict(set)
for t in climb:
    names[fam_of(t)].add(t["task_name"])
rows = []
for f in FAMS:
    n = Counter(t["task_name"] for t in climb if fam_of(t) == f)
    print(f"  {f[1]:10s} {f[0]:28s} task names: {len(names[f]):2d}  takes: {sum(n.values())}")
    for tn, c in sorted(n.items()):
        rows.append([f[0], f[1], tn, c])
write("counts_task_name_families.csv", ["family", "university", "task_name", "takes"], rows)
print("  Rock Climbing takes per university:", dict(Counter(t["university_name"] for t in climb)), "(release v2)")

# ---- labels
rc = []
for sp in ("train", "val"):
    for a in prof[sp]:
        if a["scenario_name"] == "Rock Climbing":
            rc.append((sp, a))
rec_uid = Counter(a["take_uid"] for _, a in rc)
print(f"\n== labelled Rock Climbing records (train+val): {len(rc)}; distinct takes {len(rec_uid)}; takes with more than one record: {sum(1 for v in rec_uid.values() if v > 1)}")
missing = [a for _, a in rc if a["take_uid"] not in by_uid]
print(f"   labelled records whose take is not a Rock Climbing take in takes.json: {len(missing)}")
split_mismatch = sum(1 for sp, a in rc if splits.get(a["take_uid"]) != sp)
print(f"   labelled records whose splits.json split differs from the file they are in: {split_mismatch}")
lab_of = defaultdict(set)
for _, a in rc:
    lab_of[a["take_uid"]].add(a["proficiency_score"])
print(f"   takes with more than one distinct label: {sum(1 for v in lab_of.values() if len(v) > 1)}")

# participants cross-check
p_origin = {p["participant_uid"]: (p["origin_participant_id"], p["university_id"]) for p in parts}
agree = disagree = nulls = 0
for _, a in rc:
    t = by_uid.get(a["take_uid"])
    if not t:
        continue
    if t["participant_uid"] is None:
        nulls += 1
    elif p_origin.get(t["participant_uid"], (None,))[0] == a["origin_participant_id"]:
        agree += 1
    else:
        disagree += 1
print(f"   climber id check (proficiency origin_participant_id vs participants.json via takes.json): agree {agree}, disagree {disagree}, take has no participant_uid {nulls}")

# ---- cameras
def exo_n(t):
    return sum(1 for k in t["frame_aligned_videos"] if EXO.match(k))

def exo_capture(t):
    return sum(1 for c in t["capture"]["cameras"] if not c["is_ego"])

cam_mismatch = sum(1 for t in climb if exo_n(t) != exo_capture(t))
print(f"\n== exo cameras: takes where frame_aligned_videos count differs from capture.cameras non-ego count: {cam_mismatch} of {len(climb)}")

# ---- per family
summ, lab_rows, cam_rows, set_rows = [], [], [], []
for f in FAMS:
    ts = [t for t in climb if fam_of(t) == f]
    uids = {t["take_uid"] for t in ts}
    recs = [(sp, a) for sp, a in rc if a["take_uid"] in uids]
    labelled = {a["take_uid"] for _, a in recs}
    clim = {a["origin_participant_id"] for _, a in recs}
    per_clim = defaultdict(set)
    for _, a in recs:
        per_clim[a["origin_participant_id"]].add(a["proficiency_score"])
    multi = sum(1 for v in per_clim.values() if len(v) > 1)
    sp_ct = Counter(splits.get(t["take_uid"], "none") for t in ts)
    dur = [t["duration_sec"] for t in ts]
    ex = Counter(exo_n(t) for t in ts)
    nulls_f = sum(1 for t in ts if t["participant_uid"] is None)
    summ.append([f[0], f[1], len(ts), sp_ct.get("train", 0), sp_ct.get("val", 0), sp_ct.get("test", 0), sp_ct.get("none", 0),
                 len(labelled), len(recs), len(clim), multi, nulls_f, len({t["physical_setting_uid"] for t in ts}),
                 round(min(dur), 1), round(statistics.median(dur), 1), round(max(dur), 1), ex.get(0, 0)])
    for sp in ("train", "val"):
        for lab in sorted({a["proficiency_score"] for _, a in recs}):
            r = [a for s, a in recs if s == sp and a["proficiency_score"] == lab]
            lab_rows.append([f[0], f[1], sp, lab, len(r), len({a["take_uid"] for a in r}), len({a["origin_participant_id"] for a in r})])
    for n in sorted(ex):
        cam_rows.append([f[0], f[1], n, ex[n]])
    for fld in LOWCARD:
        c = Counter(str(t[fld]) for t in ts)
        if len(c) <= 20:
            for v, n in sorted(c.items()):
                set_rows.append([f[0], f[1], fld, v, n])
        else:
            set_rows.append([f[0], f[1], fld, f"<{len(c)} distinct values, not listed>", len(ts)])

write("counts_family_summary.csv",
      ["family", "university", "takes", "takes_split_train", "takes_split_val", "takes_split_test", "takes_split_none",
       "takes_labelled", "label_records", "distinct_labelled_climbers", "climbers_with_more_than_one_label",
       "takes_with_no_climber_recorded", "distinct_physical_settings", "duration_min_s", "duration_median_s", "duration_max_s",
       "takes_with_zero_exo_cameras"], summ)
write("counts_family_labels.csv", ["family", "university", "split_file", "label", "records", "distinct_takes", "distinct_climbers"], lab_rows)
write("counts_family_exo_cameras.csv", ["family", "university", "exo_cameras", "takes"], cam_rows)
write("counts_family_settings.csv", ["family", "university", "field", "value", "takes"], set_rows)

# ---- checks (counts only)
all_by = {t["take_uid"]: t for t in takes}
unm = [(sp, a) for sp, a in rc if a["take_uid"] not in by_uid]
matched_cl = {a["origin_participant_id"] for _, a in rc if a["take_uid"] in by_uid}
checks = [
    ["labelled Rock Climbing records, train+val", len(rc)],
    ["  of which the take is a Rock Climbing take in takes.json (matched)", len(rc) - len(unm)],
    ["  unmatched, in train file", sum(1 for sp, _ in unm if sp == "train")],
    ["  unmatched, in val file", sum(1 for sp, _ in unm if sp == "val")],
    ["  unmatched, take absent from takes.json", sum(1 for _, a in unm if a["take_uid"] not in all_by)],
    ["  unmatched, take in takes.json under another scenario", sum(1 for _, a in unm if a["take_uid"] in all_by)],
    ["  unmatched, take absent from splits.json", sum(1 for _, a in unm if a["take_uid"] not in splits)],
    ["  unmatched, distinct climbers", len({a["origin_participant_id"] for _, a in unm})],
    ["  unmatched climbers who also have matched records", len({a["origin_participant_id"] for _, a in unm} & matched_cl)],
    ["matched records whose splits.json split differs from their file", sum(1 for sp, a in rc if a["take_uid"] in by_uid and splits.get(a["take_uid"]) != sp)],
    ["takes with more than one label record", sum(1 for v in rec_uid.values() if v > 1)],
    ["climber id: proficiency origin_participant_id agrees with participants.json via takes.json", agree],
    ["climber id: disagrees", disagree],
    ["climber id: take has no participant_uid", nulls],
    ["Rock Climbing takes in release v2, uniandes", sum(1 for t in climb if t["university_name"] == "uniandes")],
    ["Rock Climbing takes in release v2, minnesota", sum(1 for t in climb if t["university_name"] == "minnesota")],
    ["Rock Climbing takes in the paper (author's figure, UNVERIFIED: not checked against the paper), uniandes", 1251],
    ["Rock Climbing takes in the paper (author's figure, UNVERIFIED: not checked against the paper), minnesota", 210],
]
for (u, a, b), n in sorted(Counter((t["university_name"], exo_n(t), exo_capture(t)) for t in climb).items()):
    checks.append([f"takes: {u}, exo cameras by frame_aligned_videos={a}, non-ego cameras listed in capture={b}", n])
write("counts_checks.csv", ["check", "count"], checks)
for c in checks:
    print("  ", c[0], "=", c[1])

# climbers per label, matched records only (the take exists in takes.json as Rock Climbing), per file and combined
mrec = [(sp, a) for sp, a in rc if a["take_uid"] in by_uid]
LABELS = ["Novice", "Early Expert", "Intermediate Expert", "Late Expert"]
def climbers(sp=None, lab=None):
    return {a["origin_participant_id"] for s_, a in mrec if (sp is None or s_ == sp) and (lab is None or a["proficiency_score"] == lab)}
lab_rows2, tot = [], [0, 0, 0, 0]
for lab in LABELS:
    tr, va, co = climbers("train", lab), climbers("val", lab), climbers(None, lab)
    per_c = Counter(a["origin_participant_id"] for _, a in mrec if a["proficiency_score"] == lab)
    v = sorted(per_c.values())
    lab_rows2.append([lab, len(tr), len(va), len(tr) + len(va), len(co), len(tr & va), sum(v), v[0], statistics.median(v), v[-1]])
    tot = [tot[0] + len(tr), tot[1] + len(va), tot[2] + len(co), tot[3] + len(tr & va)]
all_c = climbers()
multi = defaultdict(set)
for _, a in mrec:
    multi[a["origin_participant_id"]].add(a["proficiency_score"])
lab_rows2.append(["<all labels>", tot[0], tot[1], tot[0] + tot[1], len(all_c), tot[3], len(mrec), "", "", ""])
lab_rows2.append(["<climbers with more than one label>", "", "", "", sum(1 for v in multi.values() if len(v) > 1), "", "", "", "", ""])
write("counts_labelled_climbers.csv",
      ["label", "climbers_train_file", "climbers_val_file", "sum_of_files", "climbers_combined", "climbers_in_both_files",
       "takes", "takes_per_climber_min", "takes_per_climber_median", "takes_per_climber_max"], lab_rows2)
print(f"\n== labelled climbers, matched records only ({len(mrec)} records)")
print(f"  {'label':22s}{'train':>6}{'val':>5}{'sum':>5}{'combined':>9}{'both':>5}{'takes':>6}  takes per climber min/median/max")
for r in lab_rows2:
    print("  " + f"{r[0]:22s}{r[1]!s:>6}{r[2]!s:>5}{r[3]!s:>5}{r[4]!s:>9}{r[5]!s:>5}{r[6]!s:>6}  {r[7]}/{r[8]}/{r[9]}")

print("\n== summary (family, university, takes, labelled takes, label records, climbers, takes with 0 exo)")
for r in summ:
    print(f"  {r[1]:10s} {r[0]:28s} takes {r[2]:5d} labelled {r[7]:4d} records {r[8]:4d} climbers {r[9]:3d} zero-exo {r[16]}")
print("\n== labels per family carrying labels")
for r in lab_rows:
    if r[4]:
        print(f"  {r[1]:10s} {r[0]:28s} {r[2]:5s} {r[3]:20s} records {r[4]:4d} takes {r[5]:4d} climbers {r[6]:3d}")
print("\n== exo cameras per take (family, n_exo: takes)")
for r in cam_rows:
    print(f"  {r[1]:10s} {r[0]:28s} {r[2]} exo: {r[3]}")
