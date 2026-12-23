"""Synthetic tests for stabilise.py and shake_lib.py (no video, no data). Run: python -m unittest evaluation/6.2_stabiliser/test_stabilise.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1]))
import shake_lib as S  # noqa: E402
import stabilise as ST  # noqa: E402
from metrics import JointSeries  # noqa: E402


def fake_motion(n=300, fps=30.0, shake_px=2.0, seed=1, drift=0.0):
    rng = np.random.default_rng(seed)
    tx = np.cumsum(np.full(n, drift)) + shake_px * rng.standard_normal(n)
    ty = shake_px * rng.standard_normal(n)
    C = S.compose(tx, ty, np.radians(0.1) * rng.standard_normal(n), 0.001 * rng.standard_normal(n))
    C[0] = np.eye(3)
    return ST.Motion(C, fps, np.ones(n, bool)), C


class T(unittest.TestCase):
    def test_full_recovers_static_point(self):
        m, C = fake_motion()
        pts = np.einsum("nij,j->ni", C[:, :2, :2], np.array([500., 800.])) + C[:, :2, 2]      # a static wall point as the camera sees it
        out = S.apply_points(m.K("full"), pts)
        self.assertLess(np.abs(out - np.array([500., 800.])).max(), 1e-9)

    def test_shake_mode_removes_highfreq_keeps_drift(self):
        m, C = fake_motion(n=600, shake_px=2.0, drift=0.5)
        pts = np.einsum("nij,j->ni", C[:, :2, :2], np.array([500., 800.])) + C[:, :2, 2]
        out = S.apply_points(m.K("shake"), pts)
        W = S.window_frames(30.0)
        self.assertLess(np.sqrt(np.mean(S.highpass(out, W) ** 2)), 0.5 * np.sqrt(np.mean(S.highpass(pts, W) ** 2)))
        self.assertGreater(out[-1, 0] - out[0, 0], 0.7 * (pts[-1, 0] - pts[0, 0]))      # the slow drift is kept

    def test_identity_motion_changes_nothing(self):
        n = 100
        m = ST.Motion(np.tile(np.eye(3), (n, 1, 1)), 30.0, np.ones(n, bool))
        j = {"a": JointSeries("a", [(float(t), 2.0 * t) if t % 7 else None for t in range(n)], [t / 30 for t in range(n)])}
        for mode in ("shake", "full"):
            o = ST.stabilise_joints(j, m, mode)
            self.assertEqual(o["a"].positions, j["a"].positions)

    def test_off_by_default_returns_same_object(self):
        j = {"a": JointSeries("a", [(1.0, 2.0)] * 5, [0, 1, 2, 3, 4])}
        self.assertIs(ST.maybe_stabilise(j, None), j)
        self.assertIs(ST.maybe_stabilise(j, None, enabled=False), j)
        with self.assertRaises(ValueError):
            ST.maybe_stabilise(j, None, enabled=True)

    def test_gaps_and_metadata_preserved(self):
        m, _ = fake_motion(n=50)
        pos = [(10.0, 20.0) if t % 5 else None for t in range(50)]
        j = {"a": JointSeries("a", pos, [t / 30 for t in range(50)], ["missing_detection" if p is None else None for p in pos], [0.9] * 50)}
        o = ST.maybe_stabilise(j, m, True)["a"]
        self.assertEqual([p is None for p in o.positions], [p is None for p in pos])
        self.assertEqual(o.gap_reasons, j["a"].gap_reasons); self.assertEqual(o.confidences, j["a"].confidences)
        self.assertEqual(o.timestamps, j["a"].timestamps)

    def test_frame_count_mismatch_raises(self):
        m, _ = fake_motion(n=50)
        with self.assertRaises(ValueError):
            ST.stabilise_joints({"a": JointSeries("a", [(1.0, 1.0)] * 10, list(range(10)))}, m)

    def test_invalid_pairs_are_identity(self):
        n = 20
        M = np.tile(np.eye(3), (n, 1, 1)); M[5, 0, 2] = 9.0
        ok = np.ones(n, bool); ok[5] = False
        C = S.cumulative(M, ok)
        self.assertTrue(np.allclose(C, np.eye(3)))

    def test_map_point_matches_joints(self):
        m, _ = fake_motion(n=40)
        j = {"a": JointSeries("a", [(100.0 + t, 50.0)] * 1 * 40 if False else [(100.0 + t, 50.0) for t in range(40)], [t / 30 for t in range(40)])}
        o = ST.stabilise_joints(j, m)["a"].positions
        self.assertTrue(np.allclose(ST.map_point(m, 17, (117.0, 50.0)), o[17]))

    def test_bad_mode(self):
        m, _ = fake_motion(n=40)
        with self.assertRaises(ValueError):
            m.K("nope")


if __name__ == "__main__":
    unittest.main()
