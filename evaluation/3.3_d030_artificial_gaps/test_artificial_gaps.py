"""Synthetic tests for the helpers of run_trials.py (no data files). Run: python evaluation/3.3_d030_artificial_gaps/test_artificial_gaps.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1]))
import run_trials as R  # noqa: E402
import occlusion_handling as oh  # noqa: E402
from metrics import JointSeries  # noqa: E402


class FakeClip:
    def __init__(self, n=300, fps=30.0):
        self.n, self.fps = n, fps
        self.conf = {j: np.full(n, 0.9) for j in R.C.BODY12}
        self.pos = {j: np.cumsum(np.ones((n, 2)), axis=0) for j in R.C.BODY12}
        self.times = np.arange(n) / fps

    def observed(self, j):
        return self.conf[j] >= 0.5


class T(unittest.TestCase):
    def test_valid_starts_need_context_and_clarity(self):
        c = FakeClip()
        c.conf["left_wrist"][100:105] = 0.6          # observed but not "clear"
        c.conf["left_wrist"][200] = 0.3              # a natural gap
        s = R.valid_starts(c, ("left_wrist",), 5)
        self.assertTrue(set(range(100 - 4, 105)).isdisjoint(s))                 # a span touching 100..104 is not clear
        self.assertTrue(all(not (st - R.CTX <= 200 <= st + 5 + R.CTX - 1) for st in s))   # context must be observed
        self.assertEqual(s.min(), R.CTX)
        self.assertLessEqual(s.max(), c.n - 5 - R.CTX)

    def test_choose_spans_keep_separation(self):
        starts = np.arange(10, 280)
        sp = R.choose_spans(starts, 10, np.random.default_rng(1))
        self.assertTrue(all(b - a >= 10 + R.SEP + 1 for a, b in zip(sp, sp[1:])))
        self.assertLessEqual(len(sp), R.CAP)

    def test_hide_really_hides_and_leaves_others(self):
        n = 100
        j = {nm: JointSeries(nm, [(float(t), 0.0) for t in range(n)], [t / 30 for t in range(n)], confidences=[0.9] * n) for nm in ("a", "b")}
        h = R.hide(j, ("a",), [20, 60], 5)
        self.assertEqual(sum(p is None for p in h["a"].positions), 10)
        self.assertTrue(all(h["a"].positions[t] is None for t in list(range(20, 25)) + list(range(60, 65))))
        self.assertIs(h["b"], j["b"])
        self.assertTrue(all(p is not None for p in j["a"].positions))             # input untouched

    def test_baselines(self):
        xy = np.array([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0], [3.0, 3.0], [4.0, 4.0]])
        lin = R.baseline_fill(xy, 1, 3, "linear")
        self.assertTrue(np.allclose(lin, xy[1:4] * 1.0))                          # a straight line is recovered exactly
        hold = R.baseline_fill(xy, 1, 3, "hold")
        self.assertTrue(np.allclose(hold, 0.0))                                   # last visible value (frame s-1)

    def test_relabel_usable(self):
        n = 40
        pos = [(float(t), 0.0) for t in range(n)]
        s = JointSeries("left_wrist", pos[:], [t / 30 for t in range(n)])
        f = oh.FilledJoint("left_wrist", s, pos, [oh.Flag.TIER3] * 5 + [oh.Flag.OBSERVED] * (n - 5), [None] * n, [None] * n)
        g = R.relabel_usable({"left_wrist": f})["left_wrist"]
        self.assertTrue(all(x == oh.Flag.TIER2 for x in g.flags[:5]))
        self.assertIs(f.flags[0], oh.Flag.TIER3)                                  # original not modified


if __name__ == "__main__":
    unittest.main()
