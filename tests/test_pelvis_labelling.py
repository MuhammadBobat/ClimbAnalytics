"""Tests for validation/label_pelvis.py and score_pelvis_labels.py. SYNTHETIC video and signals only; the GUI loop is not run."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "validation")); sys.path.insert(0, str(REPO / "tests"))
import label_pelvis as lp  # noqa: E402
import score_pelvis_labels as sp  # noqa: E402
import known_groups_eval as kg  # noqa: E402
import occlusion_handling as oh  # noqa: E402
from metrics import JointSeries  # noqa: E402


class TestSession(unittest.TestCase):
    def test_marks_intervals_undo(self):
        s = lp.LabelSession(100)
        s.mark(10, lp.MOVING); s.mark(40, lp.STATIC); s.mark(70, lp.NONE)
        self.assertEqual(s.intervals(), [(10, 39, "moving"), (40, 69, "static")])
        self.assertEqual(s.label_at(5), "none"); self.assertEqual(s.label_at(39), "moving"); self.assertEqual(s.label_at(99), "none")
        s.mark(40, lp.MOVING)                       # replaces the mark at the same frame
        self.assertEqual(s.intervals(), [(10, 69, "moving")])
        self.assertTrue(s.undo()); self.assertEqual(s.label_at(50), "static")
        s.undo(); s.undo(); s.undo(); self.assertFalse(s.undo()); self.assertEqual(s.intervals(), [])
        with self.assertRaises(ValueError):
            s.mark(100, lp.MOVING)

    def test_last_mark_runs_to_the_end(self):
        s = lp.LabelSession(50); s.mark(20, lp.STATIC)
        self.assertEqual(s.intervals(), [(20, 49, "static")])

    def test_save_resume_stores_only_frame_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            s = lp.LabelSession(60); s.mark(5, lp.MOVING); s.mark(30, lp.STATIC)
            p = lp.save(s, "t", Path(d))
            txt = p.read_text()
            self.assertEqual(set(__import__("json").loads(txt)), {"n_frames", "marks", "intervals"})
            self.assertEqual(lp.load("t", 60, Path(d)).intervals(), s.intervals())
            with self.assertRaises(ValueError):
                lp.load("t", 61, Path(d))
            self.assertEqual(lp.load("missing", 60, Path(d)).marks, [])

    def test_default_save_path_is_under_lab22_labels_only(self):
        self.assertIn(lp.LABEL_DIR.resolve(), lp.label_path("x").parents)
        with self.assertRaises(ValueError):
            lp.label_path("../escape")

    def test_synthetic_video_frames_readable(self):
        import cv2
        with tempfile.TemporaryDirectory() as d:
            v = str(Path(d) / "s.avi")
            w = cv2.VideoWriter(v, cv2.VideoWriter_fourcc(*"MJPG"), 30.0, (64, 48))
            for i in range(20):
                w.write(np.full((48, 64, 3), i * 10, np.uint8))
            w.release()
            cap = cv2.VideoCapture(v)
            self.assertEqual(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 20)
            cap.set(cv2.CAP_PROP_POS_FRAMES, 7); ok, img = cap.read()
            self.assertTrue(ok); self.assertEqual(img.shape, (48, 64, 3))


class TestScorer(unittest.TestCase):
    def test_tiou_and_runs(self):
        self.assertEqual(sp.tiou((0, 9), (0, 9)), 1.0); self.assertEqual(sp.tiou((0, 9), (10, 19)), 0.0)
        self.assertAlmostEqual(sp.tiou((0, 9), (5, 14)), 5 / 15)
        self.assertEqual(sp.runs(np.array([0, 1, 1, 0, 1], bool)), [(1, 2), (4, 4)])

    def test_perfect_and_opposite_agreement(self):
        a = np.array([-1] * 5 + [1] * 10 + [0] * 10 + [-1] * 5)
        s = sp.score(a, a.copy())
        self.assertEqual(s["frame_agreement"], 1.0); self.assertEqual(s["share_tiou_ge05_moving"], 1.0); self.assertEqual(s["n_labelled"], 20)
        flipped = np.where(a >= 0, 1 - a, a)
        s2 = sp.score(a, flipped)
        self.assertEqual(s2["frame_agreement"], 0.0); self.assertEqual(s2["share_tiou_gt0_moving"], 0.0)

    def test_unknown_frames_are_not_scored_and_are_reported(self):
        a = np.array([1, 1, 0, 0]); p = np.array([1, -1, 0, -1])
        s = sp.score(a, p)
        self.assertEqual(s["frame_agreement"], 1.0); self.assertEqual(s["unknown_share_of_labelled"], 0.5)

    def test_grid_scoring_on_a_synthetic_clip_flags_primary_and_leaves_config_alone(self):
        cfgp = REPO / "validation/known_groups_config.json"
        before = hashlib.sha256(cfgp.read_bytes()).hexdigest()
        import json
        cfg = json.loads(cfgp.read_text())
        n = 600
        rng = np.random.default_rng(1)
        moving = np.zeros(n, bool); moving[150:300] = True; moving[450:540] = True
        body = np.cumsum(np.where(moving, 6.0 + rng.normal(0, 0.5, n), 0.0)[:, None] * np.array([1, 1]), axis=0)
        base = {"left_shoulder": (-40, -200), "right_shoulder": (40, -200), "left_hip": (-30, 0), "right_hip": (30, 0),
                "left_elbow": (-60, -120), "right_elbow": (60, -120), "left_wrist": (-70, -50), "right_wrist": (70, -50),
                "left_knee": (-30, 100), "right_knee": (30, 100), "left_ankle": (-30, 200), "right_ankle": (30, 200)}
        joints = {j: JointSeries(j, [tuple(np.array(b) + body[t] + rng.normal(0, 0.3, 2)) for t in range(n)],
                                 [t / 30.0 for t in range(n)], [None] * n, [0.9] * n) for j, b in base.items()}
        author = np.where(moving, 1, 0)
        rows = sp.score_grid(oh.fill_gaps(joints), author, cfg)
        self.assertEqual(len(rows), len(cfg["grid"]["threshold_z"]) * len(cfg["grid"]["min_state_duration_s"]))
        self.assertEqual(sum(r["primary"] for r in rows), 1)
        prim = [r for r in rows if r["primary"]][0]
        self.assertEqual((prim["threshold_z"], prim["min_state_duration_s"]), (1.0, 0.2))
        self.assertGreater(prim["frame_agreement"], 0.7)
        self.assertEqual(hashlib.sha256(cfgp.read_bytes()).hexdigest(), before)

    def test_scorer_refuses_output_inside_repo(self):
        with self.assertRaises(SystemExit):
            sp.main(["--keypoints", "x.csv", "--labels", "x", "--out", str(REPO / "out.csv")])


if __name__ == "__main__":
    unittest.main()
