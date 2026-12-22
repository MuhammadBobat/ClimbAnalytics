"""
Counts only (D-045, exploratory): how many of the clips in footage/test open with a climber-free frame, i.e. a
frame with no person detected. Criterion written before the run:
  - detector: validation/weights/yolov8n.pt (the person-box source, D-011), class 0 (person), confidence >= 0.25
    (ultralytics default), image size 640, CPU;
  - a frame is "person-free" if it has no detection of class 0 at that confidence (a bystander counts as a person);
  - per clip: is frame 0 person-free; and the index and time of the first frame with a person, scanning the first
    MAX_SCAN frames (every frame, so a short empty stretch is not missed). No frame or image is written anywhere.
Limits: a missed detection (climber partly out of frame, or small) counts as "free"; so this can only overcount.
usage: ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.9/opening_frame_check.py
"""
import csv
from pathlib import Path

import cv2
from ultralytics import YOLO

REPO = Path(__file__).resolve().parents[2]
CONF, MAX_SCAN = 0.25, 300


def main():
    model = YOLO(str(REPO / "validation/weights/yolov8n.pt"))
    rows = []
    for clip in sorted((REPO / "footage/test").glob("*.MOV")):
        cap = cv2.VideoCapture(str(clip))
        fps = cap.get(cv2.CAP_PROP_FPS) or float("nan")
        free_flags = []
        for i in range(MAX_SCAN):
            ok, frame = cap.read()
            if not ok:
                break
            r = model.predict(frame, imgsz=640, conf=CONF, classes=[0], device="cpu", verbose=False)[0]
            free_flags.append(len(r.boxes) == 0)
        cap.release()
        first_person = next((i for i, f in enumerate(free_flags) if not f), None)
        rows.append(dict(clip=clip.name, fps=round(fps, 2), frames_scanned=len(free_flags),
                         frame0_person_free=bool(free_flags and free_flags[0]),
                         first_person_frame=first_person,
                         first_person_s=None if first_person is None else round(first_person / fps, 2),
                         person_free_frames_in_scan=sum(free_flags)))
    out = Path(__file__).with_name("opening_frame_counts.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"clips: {len(rows)}; frame 0 person-free: {sum(r['frame0_person_free'] for r in rows)}")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
