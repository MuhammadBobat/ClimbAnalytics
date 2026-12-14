"""
Short GPU probe for step 0.5.4a (DECISIONS.md D-017b): environment check, time
per training iteration against data loader workers and image size, GPU memory on
the images with the most instances, arm A's epoch time, and a test that a
stopped run resumes. Writes only under <run_dir>/probe. Not training of any arm.

Usage: python csf_probe.py <combined_dir> <yolov8n-seg.pt> <run_dir>
"""

import json
import random
import sys
import time
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).parent))
from train_hold_detector import add_stop_callbacks  # noqa: E402

class Stop(Exception):
    pass


def kill(trainer):
    raise Stop


def main():
    data, weights, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) / "probe"
    out.mkdir(parents=True, exist_ok=True)
    print("GPU", torch.cuda.get_device_name(0), torch.cuda.get_device_properties(0).total_memory / 1e9, "GB", flush=True)

    entries = [str(data / line[2:]) for line in (data / "train_b.txt").read_text().splitlines()]
    sample = random.Random(0).sample(entries, 640)
    rows = lambda p: len(Path(p.replace("/images/", "/labels/")).with_suffix(".txt").read_text().splitlines())
    dense = sorted(set(entries), key=rows, reverse=True)[:64]


    def make_yaml(name, train):
        (out / f"{name}.txt").write_text("\n".join(train) + "\n")
        d = yaml.safe_load((data / "data_a.yaml").read_text())
        d.update(path=str(data), train=str(out / f"{name}.txt"))
        (out / f"{name}.yaml").write_text(yaml.safe_dump(d, sort_keys=False))
        return str(out / f"{name}.yaml")


    sample_yaml, dense_yaml = make_yaml("sample", sample), make_yaml("dense", dense)


    def run(label, data_yaml, imgsz, workers, epochs):
        marks = []
        model = YOLO(weights)
        add_stop_callbacks(model)
        model.add_callback("on_train_epoch_start", lambda t: marks.append([time.time()]))
        model.add_callback("on_train_epoch_end", lambda t: marks[-1].append(time.time()))
        model.add_callback("on_fit_epoch_end", lambda t: len(marks[-1]) == 2 and marks[-1].append(time.time()))
        torch.cuda.reset_peak_memory_stats()
        model.train(data=data_yaml, imgsz=imgsz, batch=16, workers=workers, epochs=epochs, seed=0, device=0,
                    project=str(out), name=label, exist_ok=True, plots=False)
        res = {"label": label, "imgsz": imgsz, "workers": workers,
               "train_s_per_epoch": [round(m[1] - m[0], 1) for m in marks],
               "val_s_per_epoch": [round(m[2] - m[1], 1) for m in marks if len(m) > 2],
               "iterations_per_epoch": len(model.trainer.train_loader),
               "peak_reserved_GB": round(torch.cuda.max_memory_reserved() / 1e9, 1)}
        print("PROBE", json.dumps(res), flush=True)


    for w in (4, 8, 12):
        run(f"w{w}", sample_yaml, 1024, w, 2)
    run("dense1024", dense_yaml, 1024, 8, 2)
    run("px1280", sample_yaml, 1280, 8, 2)
    run("dense1280", dense_yaml, 1280, 8, 2)
    run("armA", str(data / "data_a.yaml"), 1024, 8, 6)


    # Resume test: stop after the first epoch, then resume from last.pt.
    m = YOLO(weights)
    m.add_callback("on_model_save", kill)
    try:
        m.train(data=str(data / "data_a.yaml"), imgsz=640, epochs=3, device=0, project=str(out), name="resume",
                exist_ok=True, plots=False)
    except Stop:
        pass
    m = YOLO(str(out / "resume" / "weights" / "last.pt"))
    add_stop_callbacks(m)
    m.train(resume=True)
    print("PROBE resume epochs in results.csv:", len((out / "resume" / "results.csv").read_text().splitlines()) - 1)


if __name__ == "__main__":
    main()
