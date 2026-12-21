"""
Step 0.5.5 stage 2 (PROTOCOL.md addendum A6): how much the author changed arm B's proposals on the 23 volume
calibration photos. Per photo and class: proposals, accepted, edited, deleted, added, final.

Matching (assistant's choices, no literature source; every pair's IoU is written so the counts do not rest on the
cut-offs alone): polygons are rasterised with hold_detection._polygon_mask at the photo size in
volume_pack_index.csv; within one photo, all proposal/corrected pairs are ranked by mask IoU and paired greedily,
highest first, each polygon used once, if IoU >= SAME_OBJECT_IOU. A pair is "accepted" if the class is unchanged and
IoU >= ACCEPTED_IOU (allows for Roboflow's coordinate rounding), otherwise "edited" (a class change is always
"edited" and is counted under the corrected class). Unpaired proposals are "deleted"; unpaired corrected polygons
are "added".

BIAS: the labels start from detector proposals; volumes or holds arm B missed can stay missing.

usage: python3.14 evaluation/0.5.5/compare_corrections.py <corrected_export_dir>
           [--proposals evaluation/0.5.5/volume_proposals/labels] [--index evaluation/0.5.5/volume_pack_index.csv]
           [--out evaluation/0.5.5]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "training"))
sys.path.insert(0, str(HERE))
from check_seg_labels import check_label_file, load_class_names  # noqa: E402
from hold_detection import _polygon_mask  # noqa: E402
from volume_mask_check import photo_id_of, protocol_names, read_export  # noqa: E402

SAME_OBJECT_IOU = 0.5
ACCEPTED_IOU = 0.99
PROPOSAL_NAMES = ["volume", "hold"]  # volume_proposals.py writes data.yaml names: [volume, hold]


def read_labels(path: Path, names: list[str], W: int, H: int) -> list[tuple[str, np.ndarray]]:
    out = []
    for line in path.read_text().splitlines():
        t = line.split()
        if t:
            out.append((names[int(t[0])], np.array(t[1:], float).reshape(-1, 2) * [W, H]))
    return out


def iou(a: np.ndarray, b: np.ndarray) -> float:
    """Mask IoU of two pixel polygons, rasterised by the runtime rasteriser inside their joint bounding window."""
    x0, y0 = np.floor(np.minimum(a.min(0), b.min(0))).astype(int)
    x1, y1 = np.ceil(np.maximum(a.max(0), b.max(0))).astype(int)
    ax0, ay0, ax1, ay1 = *a.min(0), *a.max(0)
    bx0, by0, bx1, by1 = *b.min(0), *b.max(0)
    if ax1 < bx0 or bx1 < ax0 or ay1 < by0 or by1 < ay0:
        return 0.0
    shape = (y1 - y0 + 2, x1 - x0 + 2)
    ma = _polygon_mask(shape, [(x - x0, y - y0) for x, y in a])
    mb = _polygon_mask(shape, [(x - x0, y - y0) for x, y in b])
    # Explicit ufuncs, not `ma | mb` / `ma & mb`: under NumPy 2.2.6 on Python 3.14 the operators' temporary elision
    # can write the result into a local operand (>= 256 KiB) inside a function, giving wrong, order-dependent IoUs
    # (found 2026-12-21; PROTOCOL.md addendum B5). Explicit ufunc calls never elide.
    u = int(np.count_nonzero(np.logical_or(ma, mb)))
    return float(np.count_nonzero(np.logical_and(ma, mb)) / u) if u else 0.0


def compare_photo(props: list[tuple[str, np.ndarray]], corr: list[tuple[str, np.ndarray]]):
    """Returns (pairs, counts). pairs: dicts with indices, classes, IoU, outcome. counts: {class: {...}}."""
    cand = sorted(((iou(p[1], c[1]), i, j) for i, p in enumerate(props) for j, c in enumerate(corr)), reverse=True)
    used_p, used_c, pairs = set(), set(), []
    for v, i, j in cand:
        if v < SAME_OBJECT_IOU:
            break
        if i in used_p or j in used_c:
            continue
        used_p.add(i)
        used_c.add(j)
        same = props[i][0] == corr[j][0]
        pairs.append(dict(proposal=i + 1, corrected=j + 1, proposal_cls=props[i][0], corrected_cls=corr[j][0],
                          iou=round(v, 4), outcome="accepted" if same and v >= ACCEPTED_IOU else "edited",
                          class_changed=int(not same)))
    counts = {k: dict(proposals=0, accepted=0, edited=0, deleted=0, added=0, final=0) for k in PROPOSAL_NAMES}
    for cls, _ in props:
        counts[cls]["proposals"] += 1
    for cls, _ in corr:
        counts[cls]["final"] += 1
    for pr in pairs:
        counts[pr["corrected_cls"]][pr["outcome"]] += 1
    for i, (cls, _) in enumerate(props):
        if i not in used_p:
            counts[cls]["deleted"] += 1
            pairs.append(dict(proposal=i + 1, corrected="", proposal_cls=cls, corrected_cls="", iou="", outcome="deleted",
                              class_changed=0))
    for j, (cls, _) in enumerate(corr):
        if j not in used_c:
            counts[cls]["added"] += 1
            pairs.append(dict(proposal="", corrected=j + 1, proposal_cls="", corrected_cls=cls, iou="", outcome="added",
                              class_changed=0))
    return pairs, counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_dir", type=Path)
    ap.add_argument("--proposals", type=Path, default=HERE / "volume_proposals/labels")
    ap.add_argument("--index", type=Path, default=HERE / "volume_pack_index.csv")
    ap.add_argument("--out", type=Path, default=HERE)
    a = ap.parse_args(argv)
    export_names = load_class_names(a.export_dir / "data.yaml")
    names = protocol_names(export_names)
    if names is None:
        print(f"class names are {export_names}; expected {PROPOSAL_NAMES} or a mapping in "
              "volume_mask_check.EXPORT_NAME_MAP", file=sys.stderr)
        return 2
    print(f"export class names {export_names} -> {names} (PROTOCOL.md addendum B1)")
    print(f"matching rule (PROTOCOL.md addendum A6): greedy one-to-one by mask IoU, highest first; same object if "
          f"IoU >= {SAME_OBJECT_IOU}; accepted = same class and IoU >= {ACCEPTED_IOU}; edited = other matched pairs "
          "(incl. any class change, counted under the corrected class); deleted = unmatched proposal; "
          "added = unmatched corrected polygon")
    index = {r["photo_id"]: r for r in csv.DictReader(open(a.index))}
    problems = []
    exported = {}
    for img, lab in read_export(a.export_dir):
        pid = photo_id_of(img.stem)
        if pid not in index:
            problems.append(f"{img.name}: not in the index")
            continue
        if not lab.exists():
            problems.append(f"{img.name}: no label file")
            continue
        probs, _ = check_label_file(lab, len(names))
        problems += [f"{lab.name} line {p.line_no}: {p.reason}" for p in probs]
        exported[pid] = lab
    if problems:
        print("problems; nothing computed:", *problems, sep="\n  ", file=sys.stderr)
        return 2
    count_rows, pair_rows = [], []
    for pid in sorted(index):
        W, H = int(index[pid]["width"]), int(index[pid]["height"])
        props = read_labels(a.proposals / f"{pid}.txt", PROPOSAL_NAMES, W, H)
        if pid not in exported:
            count_rows.append(dict(photo_id=pid, set=index[pid]["set"], cls="(photo not in export)"))
            continue
        corr = read_labels(exported[pid], names, W, H)
        pairs, counts = compare_photo(props, corr)
        for cls, c in counts.items():
            count_rows.append(dict(photo_id=pid, set=index[pid]["set"], cls=cls, **c))
        pair_rows += [dict(photo_id=pid, **p) for p in pairs]
    a.out.mkdir(parents=True, exist_ok=True)
    fields = ["photo_id", "set", "cls", "proposals", "accepted", "edited", "deleted", "added", "final"]
    with open(a.out / "corrections_per_photo.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(count_rows)
    if pair_rows:
        with open(a.out / "corrections_pairs.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pair_rows[0]))
            w.writeheader()
            w.writerows(pair_rows)
    md = ["# Corrections to arm B's volume-photo proposals (generated by compare_corrections.py)", "",
          f"Export `{a.export_dir}`. Same object: mask IoU >= {SAME_OBJECT_IOU}; accepted: same class and IoU >= "
          f"{ACCEPTED_IOU} (assistant choices; every IoU in `corrections_pairs.csv`). **Bias:** labels start from "
          "detector proposals; objects arm B missed stay missing unless the author added them.", "",
          "| photo | set | class | proposals | accepted | edited | deleted | added | final |", "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['photo_id']} | {r['set']} | {r['cls']} | " + " | ".join(str(r.get(k, "")) for k in fields[3:]) + " |"
           for r in count_rows]
    tot = {cls: {k: sum(int(r[k]) for r in count_rows if r["cls"] == cls) for k in fields[3:]} for cls in PROPOSAL_NAMES}
    md += ["", "| total | | class | " + " | ".join(fields[3:]) + " |", "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| all photos | | {cls} | " + " | ".join(str(t[k]) for k in fields[3:]) + " |" for cls, t in tot.items()]
    (a.out / "corrections.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[-4:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
