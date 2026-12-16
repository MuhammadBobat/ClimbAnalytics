"""
Merge test at inference, no training (DECISIONS.md D-034). Arms B and C on the
author's 4 VALIDATION photos only; the test photos are not read.

Two validations per arm with the same settings as training/evaluate_arms.py
(imgsz 1024, batch 1, CPU, ultralytics defaults otherwise):
  three: unchanged, three classes.
  merged: agnostic_nms=True (ultralytics' class-agnostic NMS at its default IoU,
    not tuned), then predicted and ground-truth `volume` are relabelled `hold`.
    Class-agnostic NMS does not look at the class, so relabelling after it gives
    the same boxes as relabelling before it. It also applies between hold and
    descent_hold.

Run with: python3.14 evaluation/0.5.4b/merge_test.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import tempfile
from pathlib import Path

import ultralytics
import yaml
from ultralytics import YOLO
from ultralytics.models.yolo.segment import SegmentationValidator

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ARMS = {"B": "b", "C": "c2"}
HOLD, VOLUME = 0, 2


class MergedValidator(SegmentationValidator):
    def postprocess(self, preds):
        out = super().postprocess(preds)
        for p in out:
            p["cls"][p["cls"] == VOLUME] = HOLD
        return out

    def _prepare_batch(self, si, batch):
        b = super()._prepare_batch(si, batch)
        b["cls"] = b["cls"].clone()
        b["cls"][b["cls"] == VOLUME] = HOLD
        return b


def main():
    combined = REPO / "training" / "combined"
    names = yaml.safe_load((combined / "data_a.yaml").read_text())["names"]
    assert names[HOLD] == "hold" and names[VOLUME] == "volume"
    val_dir = combined / "own" / "val" / "images"
    photos = sorted(p.name.split("_HEIC")[0] for p in val_dir.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    manifest = json.loads((REPO / "training" / "manifest_0.5.4a.json").read_text())
    assert photos == manifest["own_split"]["val"], photos

    rows, info = [], {"ultralytics": ultralytics.__version__, "photos": photos, "arms": {}}
    with tempfile.TemporaryDirectory() as tmp:
        # a data yaml with no test entry, so the test photos cannot be read
        data = Path(tmp) / "val_only.yaml"
        data.write_text(yaml.safe_dump({"train": str(val_dir), "val": str(val_dir), "nc": 3, "names": names}))
        for arm, run in ARMS.items():
            path = REPO / "training" / "checkpoints" / run / "weights" / "best.pt"
            for mode in ("three", "merged"):
                model = YOLO(str(path))
                kw = {} if mode == "three" else {"validator": MergedValidator, "agnostic_nms": True}
                m = model.val(data=str(data), split="val", imgsz=1024, batch=1, device="cpu",
                              plots=False, project=tmp, name=f"{arm}_{mode}", **kw)
                pos = {c: i for i, c in enumerate(m.box.ap_class_index)}
                for c, name in m.names.items():
                    if c not in pos:
                        continue
                    for kind, metric in (("box", m.box), ("mask", m.seg)):
                        i = pos[c]
                        rows.append([arm, mode, name, kind, int(m.nt_per_class[c]),
                                     *[f"{v:.4f}" for v in (metric.p[i], metric.r[i], metric.ap50[i], metric.ap[i])]])
            info["arms"][arm] = {"checkpoint_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    with open(OUT / "merge_test.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "mode", "class", "type", "instances", "precision", "recall", "mAP50", "mAP50-95"])
        w.writerows(rows)
    (OUT / "merge_test_info.json").write_text(json.dumps(info, indent=1) + "\n")
    print((OUT / "merge_test.csv").read_text())


if __name__ == "__main__":
    main()
