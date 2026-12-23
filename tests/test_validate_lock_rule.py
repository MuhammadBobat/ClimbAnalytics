"""
Tests for the --lock-rule option of validation/validate_vitpose.py (DECISIONS.md D-027): the gated rule is the default
(adopted 2026-11-03), the legacy rule stays available and unchanged, GATED_LOCK_PARAMS are pinned, and process_video
writes the documented files in each mode. The detector and the pose model are replaced by scripted fakes; nothing here
is a measurement and no real model is loaded.

Run from the repo root:  python3 -m unittest discover -s tests -t .
"""

import csv
import importlib.util
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import cv2
import numpy as np

from person_lock import Box, LockParams, LockState, select_climber_box

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("validate_vitpose", REPO_ROOT / "validation" / "validate_vitpose.py")
vv = importlib.util.module_from_spec(_spec)
sys.modules["validate_vitpose"] = vv
_spec.loader.exec_module(vv)

CLIMBER = vv.PersonBox(60, 20, 30, 100, 0.9)       # centre (75, 70), h 100
BYSTANDER = vv.PersonBox(250, 150, 12, 25, 0.7)     # far and small
CLIMBER_WEAK = vv.PersonBox(62, 22, 30, 98, 0.3)    # a rescue-tier box on the climber

# per frame: the boxes the fake detector returns when asked for confidence >= 0.1
SCRIPT = [[CLIMBER], [CLIMBER], [], [BYSTANDER, CLIMBER_WEAK], [BYSTANDER, CLIMBER_WEAK], [BYSTANDER, CLIMBER]]


def make_video(path: Path, n: int) -> None:
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (320, 240))
    for _ in range(n):
        w.write(np.zeros((240, 320, 3), dtype=np.uint8))
    w.release()


class FakeDetector:
    """Replaces detect_person_boxes: returns the scripted boxes with conf >= the requested threshold."""
    def __init__(self):
        self.i = 0

    def __call__(self, detector, frame, conf_threshold, device):
        boxes = [b for b in SCRIPT[self.i] if b.conf >= conf_threshold]
        self.i += 1
        return boxes


def fake_run_pose(pose_processor, pose_model, image, box, device):
    return np.zeros((17, 2)) + [box.x, box.y], np.full(17, 0.9)


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class ParserTests(unittest.TestCase):
    def test_gated_is_the_default_and_legacy_is_accepted(self):
        p = vv.build_parser()
        self.assertEqual(p.parse_args([]).lock_rule, "gated")
        self.assertEqual(p.parse_args(["--lock-rule", "legacy"]).lock_rule, "legacy")
        self.assertEqual(p.parse_args(["--lock-rule", "gated"]).lock_rule, "gated")
        with self.assertRaises(SystemExit):
            p.parse_args(["--lock-rule", "other"])

    def test_gated_parameters_are_pinned(self):
        self.assertEqual(vv.GATED_LOCK_PARAMS, dict(gate_g0=0.25, gate_v=0.0, size_s=1.75, size_k=10,
                                                    conf_rescue=0.1, release_n=None))
        LockParams(conf_main=0.5, **vv.GATED_LOCK_PARAMS)      # valid with the default --bbox-conf

    def test_legacy_rule_is_unchanged(self):
        # select_person_box equals person_lock's legacy parameters on a scripted sequence
        prev, st = None, LockState()
        for boxes in SCRIPT:
            main = [b for b in boxes if b.conf >= 0.5]
            want = vv.select_person_box(main, prev)
            got, st, _ = select_climber_box([Box(b.x, b.y, b.w, b.h, b.conf) for b in main], st, LockParams.legacy())
            self.assertEqual(None if want is None else (want.x, want.y, want.w, want.h),
                             None if got is None else (got.x, got.y, got.w, got.h))
            if want is not None:
                prev = want.center


class ProcessVideoTests(unittest.TestCase):
    def run_mode(self, mode):
        d = Path(tempfile.mkdtemp())
        video = d / "clip.mp4"
        make_video(video, len(SCRIPT))
        out = d / "out"
        out.mkdir()
        saved = vv.detect_person_boxes, vv.run_pose
        vv.detect_person_boxes, vv.run_pose = FakeDetector(), fake_run_pose
        try:
            vv.process_video(video, out, None, None, None, "cpu",
                             Namespace(max_frames=None, bbox_conf=0.5, lock_rule=mode))
        finally:
            vv.detect_person_boxes, vv.run_pose = saved
        return out

    def boxes_by_frame(self, out):
        res = {}
        for r in read(out / "clip_keypoints.csv"):
            res.setdefault(int(r["frame_idx"]), (float(r["bbox_x"]), float(r["bbox_w"]), int(r["n_person_boxes"])))
        return res

    def test_legacy_writes_only_the_original_files_and_follows_the_bystander(self):
        out = self.run_mode("legacy")
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["clip_flags.csv", "clip_keypoints.csv", "clip_overlay.mp4"])
        b = self.boxes_by_frame(out)
        self.assertEqual(b[3][0], 250)           # the bystander is the only box >= 0.5: legacy accepts it
        self.assertEqual(b[4][0], 250)
        self.assertEqual(b[5][0], 250)           # and keeps it even when the climber is back (the D-024 failure)
        self.assertEqual(set(b) , {0, 1, 3, 4, 5})   # frame 2 has no box
        header = open(out / "clip_keypoints.csv").readline().strip().split(",")
        self.assertEqual(header[-1], "n_person_boxes")

    def test_gated_keeps_the_climber_and_logs_the_rejection(self):
        out = self.run_mode("gated")
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["clip_flags.csv", "clip_keypoints.csv", "clip_lock.csv", "clip_lock_frames.csv",
                          "clip_overlay.mp4"])
        b = self.boxes_by_frame(out)
        self.assertEqual(b[3][0], 62)            # the weak box on the climber, accepted through the rescue tier
        self.assertEqual(b[4][0], 62)
        self.assertEqual(b[5][0], 60)
        self.assertNotIn(2, b)                   # a frame with no box at all stays dropped
        self.assertEqual(b[3][2], 1)             # n_person_boxes still counts boxes >= --bbox-conf (the bystander)
        header = open(out / "clip_keypoints.csv").readline().strip().split(",")
        self.assertEqual(header[-1], "n_person_boxes")
        tiers = {int(r["frame_idx"]): r["tier"] for r in read(out / "clip_lock_frames.csv")}
        self.assertEqual([tiers[i] for i in range(6)], ["first", "main", "none", "rescue", "rescue", "main"])
        rej = read(out / "clip_lock.csv")
        self.assertEqual([int(r["frame_idx"]) for r in rej], [3, 4])
        self.assertEqual(rej[0]["check_failed"], "gate+size")
        self.assertEqual(rej[0]["rule_outcome"], "rescue")
        self.assertEqual(float(rej[0]["rejected_x"]), 250.0)

    def test_both_modes_agree_where_nothing_is_rejected(self):
        leg, gat = self.boxes_by_frame(self.run_mode("legacy")), self.boxes_by_frame(self.run_mode("gated"))
        for t in (0, 1):
            self.assertEqual(leg[t], gat[t])


class PresetTests(unittest.TestCase):
    """D-050 (proposed): the default preset and the old setting, which stays selectable."""

    def test_default_preset_is_the_yolov8l_pose_setting_and_the_old_one_is_selectable(self):
        p = vv.build_parser()
        self.assertEqual(p.parse_args([]).preset, "yolov8l-pose-gate0.5")
        self.assertIsNone(p.parse_args([]).bbox_conf)            # taken from the preset in main()
        self.assertEqual(p.parse_args(["--preset", "yolov8n-d027"]).preset, "yolov8n-d027")
        with self.assertRaises(SystemExit):
            p.parse_args(["--preset", "other"])

    def test_preset_values(self):
        new, old = vv.PRESETS["yolov8l-pose-gate0.5"], vv.PRESETS["yolov8n-d027"]
        self.assertEqual((new["weights"], new["bbox_conf"]), ("yolov8l-pose.pt", 0.25))
        self.assertEqual(new["lock"], dict(vv.GATED_LOCK_PARAMS, gate_g0=0.5))
        self.assertEqual((old["weights"], old["bbox_conf"]), ("yolov8n.pt", 0.5))
        self.assertEqual(old["lock"], vv.GATED_LOCK_PARAMS)      # the D-027 set, unchanged (0.25)
        for pr in vv.PRESETS.values():
            LockParams(conf_main=pr["bbox_conf"], **pr["lock"])  # both valid

    def test_process_video_uses_the_preset_gate(self):
        # a box 0.4 box-heights from the last centre: inside gate 0.5, outside gate 0.25
        near = vv.PersonBox(60 + 40, 20, 30, 100, 0.9)
        script = [[CLIMBER], [near]]
        got = {}
        for name, gate in (("old", 0.25), ("new", 0.5)):
            d = Path(tempfile.mkdtemp())
            make_video(d / "clip.mp4", 2)
            out = d / "out"
            out.mkdir()
            saved = vv.detect_person_boxes, vv.run_pose
            it = iter(script)
            vv.detect_person_boxes = lambda detector, frame, conf, device: [b for b in next(it) if b.conf >= conf]
            vv.run_pose = fake_run_pose
            try:
                vv.process_video(d / "clip.mp4", out, None, None, None, "cpu",
                                 Namespace(max_frames=None, bbox_conf=0.25, lock_rule="gated",
                                           lock_params=dict(vv.GATED_LOCK_PARAMS, gate_g0=gate)))
            finally:
                vv.detect_person_boxes, vv.run_pose = saved
            got[name] = sorted({int(r["frame_idx"]) for r in read(out / "clip_keypoints.csv")})
        self.assertEqual(got["old"], [0])        # gate 0.25 rejects the second box
        self.assertEqual(got["new"], [0, 1])     # gate 0.5 accepts it


class OverlayDetailTests(unittest.TestCase):
    """--overlay-detail only draws; the tracked boxes and the files written are the same with and without it."""

    def test_flag_default_off(self):
        self.assertFalse(vv.build_parser().parse_args([]).overlay_detail)
        self.assertTrue(vv.build_parser().parse_args(["--overlay-detail"]).overlay_detail)

    def test_draw_detail_marks_untracked_boxes_and_missing_frames(self):
        base = np.zeros((240, 320, 3), dtype=np.uint8)
        grey, orange = vv.PersonBox(10, 10, 40, 100, 0.2), vv.PersonBox(200, 50, 40, 100, 0.8)
        with_box = vv.draw_detail(base.copy(), 7, CLIMBER, [CLIMBER, grey, orange], 0.5)
        self.assertTrue((with_box != 0).any())
        self.assertFalse((with_box[0, :, 2] == 255).all())          # no red frame when a box is tracked
        none = vv.draw_detail(base.copy(), 8, None, [grey], 0.5)
        self.assertTrue((none[0, :, 2] == 255).all())                            # red border when nothing is tracked
        # the tracked box itself is not redrawn as a candidate: with only it as a candidate, only the frame number is drawn
        only = vv.draw_detail(base.copy(), 9, CLIMBER, [CLIMBER], 0.5)
        ref = base.copy()
        cv2.putText(ref, "frame 9", (10, ref.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        self.assertTrue((only == ref).all())

    def test_process_video_same_boxes_with_and_without_detail(self):
        res = {}
        for detail in (False, True):
            d = Path(tempfile.mkdtemp())
            make_video(d / "clip.mp4", len(SCRIPT))
            out = d / "out"
            out.mkdir()
            saved = vv.detect_person_boxes, vv.run_pose
            vv.detect_person_boxes, vv.run_pose = FakeDetector(), fake_run_pose
            try:
                vv.process_video(d / "clip.mp4", out, None, None, None, "cpu",
                                 Namespace(max_frames=None, bbox_conf=0.5, lock_rule="gated", overlay_detail=detail))
            finally:
                vv.detect_person_boxes, vv.run_pose = saved
            res[detail] = ([r["bbox_x"] for r in read(out / "clip_keypoints.csv")], sorted(p.name for p in out.iterdir()))
        self.assertEqual(res[False], res[True])


if __name__ == "__main__":
    unittest.main()
