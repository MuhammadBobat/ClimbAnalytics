"""Hold layout for one clip, under the pipeline python (D-038). Calls existing functions only, unedited:
hold_detection.load_detector / detect_holds_in_frame / sample_frames / merge_detections_across_frames (D-022, D-049) and
hold_contact.filter_climber / build_layout (D-046). The path is the evaluation/0.5.7_0.5.9 runner's: a person-free
opening frame if one exists (D-033), else the sampled-frame merge with the climber filter (ARCHITECTURE section 8.1).
Exploratory: no accuracy is claimed for the result.

usage: python hold_layout.py <video> <boxes.npy> <first_free_frame or -1> <out_dir> <checkpoint>
Writes <out_dir>/layout.json and <out_dir>/reference.jpg (the frame the layout is drawn on); prints one JSON line.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))


def main():
    video, boxes_npy, first_free, out_dir, ckpt = sys.argv[1:6]
    out = Path(out_dir)
    try:
        import hold_contact as hc
        import hold_detection as hd
        b = np.load(boxes_npy)
        boxes = {i: tuple(float(v) for v in row) for i, row in enumerate(b) if not np.isnan(row[0])}
        detector = hd.load_detector("cpu", Path(ckpt))
        names = hd.resolve_class_names(detector)
        first_free = int(first_free)
        if first_free >= 0:
            cap = cv2.VideoCapture(str(video))
            cap.set(cv2.CAP_PROP_POS_FRAMES, first_free)
            ok, frame = cap.read()
            cap.release()
            if not ok:
                raise RuntimeError("could not read the person-free frame")
            dets = [(c, p, bb, cf, first_free) for c, p, bb, cf in hd.detect_holds_in_frame(detector, frame, hd.DEFAULT_DETECTOR_CONF, "cpu")]
            merged = hd.merge_detections_across_frames(dets, hd.DEFAULT_MERGE_IOU_THRESHOLD)
            frames_by_idx, ref_idx, source, dropped = {first_free: frame}, first_free, "opening_frame", 0
        else:
            sampled = hd.sample_frames(Path(video), hd.DEFAULT_N_SAMPLE_FRAMES)
            frames_by_idx = dict(sampled)
            ref_idx = sampled[0][0]
            all_dets = []
            for idx, fr in sampled:
                all_dets += [(c, p, bb, cf, idx) for c, p, bb, cf in hd.detect_holds_in_frame(detector, fr, hd.DEFAULT_DETECTOR_CONF, "cpu")]
            kept, dropped = hc.filter_climber(all_dets, boxes)
            merged = hd.merge_detections_across_frames(kept, hd.DEFAULT_MERGE_IOU_THRESHOLD)
            source = "merge"
        layout = hc.build_layout(merged, names, frames_by_idx)
        cv2.imwrite(str(out / "reference.jpg"), frames_by_idx[ref_idx], [cv2.IMWRITE_JPEG_QUALITY, 85])
        (out / "layout.json").write_text(json.dumps({
            "layout_source": source, "frame_index": ref_idx, "n_detections_dropped_by_climber_filter": dropped,
            "holds": [dict(id=h.hold_id, cls=h.class_name, conf=round(h.conf, 4), source_frame=h.source_frame,
                           centroid=list(h.centroid), area=h.area, lab=list(h.lab) if h.lab else None,
                           polygon=[list(p) for p in h.polygon]) for h in layout]}))
        print(json.dumps({"ok": True, "n_holds": len(layout), "layout_source": source}))
    except Exception as exc:   # noqa: BLE001
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))


if __name__ == "__main__":
    main()
