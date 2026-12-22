"""
Runner for one clip: layout (reference frame or sampled-frame merge with the climber filter), contact timeline,
events, start holds, route (D-046, D-047; protocol PROTOCOL.md). Exploratory.

The five clips in footage/test are DEBUGGING ONLY: nothing run on them is a result. Tunable values are required
explicit arguments; without them only the layout is produced. Any value given here is written to summary.json with
"debug_values": true when --debug-values is passed, so it can never be mistaken for a swept value.

usage (repo root, NumPy 2.3.2 env):
  ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.7_0.5.9/run_clip.py --clip footage/test/IMG_2412.MOV \
      --out <dir> [--reference img.png] [--margin M --min-duration S --window S --cutoff DE --radius-k K --debug-values]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import hold_contact as hc  # noqa: E402
import hold_detection as hd  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402

PERSON_CONF, SCAN_FRAMES = 0.25, 300  # the opening_frame_check criterion (D-045 count)


def scan_person_free(video: Path, max_scan: int = SCAN_FRAMES):
    from ultralytics import YOLO
    model = YOLO(str(REPO / "validation/weights/yolov8n.pt"))
    cap = cv2.VideoCapture(str(video))
    flags = []
    for _ in range(max_scan):
        ok, frame = cap.read()
        if not ok:
            break
        r = model.predict(frame, imgsz=640, conf=PERSON_CONF, classes=[0], device="cpu", verbose=False)[0]
        free = len(r.boxes) == 0
        flags.append(free)
        if free:
            break
    cap.release()
    return flags


def read_frame(video: Path, idx: int):
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, frame = cap.read()
    cap.release()
    return frame if ok else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", type=Path, required=True)
    ap.add_argument("--keypoints", type=Path)
    ap.add_argument("--checkpoint", type=Path, default=REPO / "training/checkpoints/b/weights/best.pt")
    ap.add_argument("--reference", type=Path, help="explicit person-free image from the same camera position")
    ap.add_argument("--no-reference-scan", action="store_true")
    ap.add_argument("--n-sample-frames", type=int, default=hd.DEFAULT_N_SAMPLE_FRAMES)
    ap.add_argument("--conf", type=float, default=hd.DEFAULT_DETECTOR_CONF)
    ap.add_argument("--iou", type=float, default=hd.DEFAULT_MERGE_IOU_THRESHOLD)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--no-climber-filter", action="store_true")
    ap.add_argument("--margin", type=float)
    ap.add_argument("--min-duration", type=float)
    ap.add_argument("--window", type=float)
    ap.add_argument("--cutoff", type=float)
    ap.add_argument("--radius-k", type=float)
    ap.add_argument("--debug-values", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    kp = a.keypoints or REPO / f"validation/output_full_lock1/{a.clip.stem}_keypoints.csv"
    rows = list(csv.DictReader(open(kp)))
    boxes = hc.read_climber_boxes(rows)
    detector = hd.load_detector(a.device, a.checkpoint)
    names = hd.resolve_class_names(detector)
    summary = dict(clip=a.clip.name, checkpoint=str(a.checkpoint), debug_values=bool(a.debug_values))

    # ---- layout
    frames_by_idx, layout_frame_idx = {}, None
    ref_frame = None
    if a.reference:
        ref_frame, layout_source, ref_idx = cv2.imread(str(a.reference)), "reference_image", -1
    elif not a.no_reference_scan:
        flags = scan_person_free(a.clip)
        i = hc.first_person_free_frame(flags)
        ref_frame, layout_source, ref_idx = (read_frame(a.clip, i), "opening_frame", i) if i is not None else (None, "merge", None)
    else:
        layout_source, ref_idx = "merge", None
    dropped = 0
    if ref_frame is not None:
        dets = [(c, p, b, cf, ref_idx) for c, p, b, cf in hd.detect_holds_in_frame(detector, ref_frame, a.conf, a.device)]
        merged = hd.merge_detections_across_frames(dets, a.iou)
        frames_by_idx = {ref_idx: ref_frame}
        layout_frame_idx = ref_idx
        summary["n_holds_filter_on"] = summary["n_holds_filter_off"] = len(merged)
    else:
        sampled = hd.sample_frames(a.clip, a.n_sample_frames)
        frames_by_idx = dict(sampled)
        layout_frame_idx = sampled[0][0]
        all_dets = []
        for idx, fr in sampled:
            all_dets += [(c, p, b, cf, idx) for c, p, b, cf in hd.detect_holds_in_frame(detector, fr, a.conf, a.device)]
        kept, dropped = hc.filter_climber(all_dets, boxes)
        merged_on = hd.merge_detections_across_frames(kept, a.iou)
        merged_off = hd.merge_detections_across_frames(all_dets, a.iou)
        summary["n_holds_filter_on"], summary["n_holds_filter_off"] = len(merged_on), len(merged_off)
        merged = merged_off if a.no_climber_filter else merged_on
        summary["climber_filter"] = "off" if a.no_climber_filter else "on"
        summary["n_detections_dropped_by_filter"] = dropped
    layout = hc.build_layout(merged, names, frames_by_idx)
    summary.update(layout_source=layout_source, n_holds=len(layout),
                   by_class={c: sum(h.class_name == c for h in layout) for c in sorted({h.class_name for h in layout})})
    json.dump([dict(hold_id=h.hold_id, cls=h.class_name, conf=round(h.conf, 4), source_frame=h.source_frame,
                    centroid=h.centroid, area=h.area, lab=h.lab, polygon=h.polygon) for h in layout],
              open(a.out / "layout.json", "w"))

    params = dict(margin=a.margin, min_duration=a.min_duration, window=a.window, cutoff=a.cutoff, radius_k=a.radius_k)
    summary["params"] = params
    route = None
    if all(v is not None for v in params.values()):
        joints = oh.fill_gaps(metrics.load_keypoints_csv(kp))
        ts = list(joints["left_wrist"].raw.timestamps)
        timeline = hc.contact_timeline(layout, joints, a.margin)
        events, stats = hc.events_from_timeline(layout, timeline, ts, a.min_duration)
        for e in events:  # D-018: no event may rest on an unknown (tier-3 / unavailable) frame
            assert all(timeline[e.limb][k].provenance != "unknown" for k in range(e.start_frame, e.end_frame + 1))
        route = hc.route_from_start_holds(layout, events, timeline, a.window, a.cutoff, a.radius_k)
        with open(a.out / "events.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["hold_id", "limb", "class", "start_frame", "end_frame", "start_s", "duration_s", "provenance"])
            for e in events:
                w.writerow([e.hold_id, e.limb, e.class_name, e.start_frame, e.end_frame, round(e.start_s, 3),
                            round(e.duration_s, 3), e.provenance])
        summary.update(n_events=len(events), events_by_limb={l: sum(e.limb == l for e in events) for l in hc.LIMBS},
                       short_dropped=stats["short_dropped"], unknown_share=stats["unknown_share"], route=route)
    else:
        summary["note"] = "layout only: contact and route placeholders not set (all five values are required)"
    json.dump(summary, open(a.out / "summary.json", "w"), indent=2, default=str)

    # overlay on the layout frame (own footage: keep out of git)
    img = frames_by_idx[layout_frame_idx].copy()
    for h in layout:
        col = {"hold": (0, 200, 0), "volume": (128, 128, 128), "descent_hold": (0, 165, 255)}.get(h.class_name, (255, 255, 255))
        if route and h.hold_id in route["route_hold_ids"]:
            col = (255, 0, 0)
        if route and h.hold_id in route["start_holds"]:
            col = (0, 0, 255)
        cv2.polylines(img, [np.array(h.polygon, np.int32).reshape(-1, 1, 2)], True, col, 2)
        cv2.putText(img, str(h.hold_id), (int(h.centroid[0]), int(h.centroid[1])), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    cv2.imwrite(str(a.out / "layout_overlay.png"), img)
    print(json.dumps({k: v for k, v in summary.items() if k != "route"}, indent=2, default=str))
    if route:
        print("route:", {k: v for k, v in route.items() if k != "colour_distance"})


if __name__ == "__main__":
    main()
