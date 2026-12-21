"""Tests for evaluation/0.5.5/stage3_rules.py on synthetic numbers only (no photo data)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation" / "0.5.5"))
import stage3_rules as r  # noqa: E402


class TestFamilyA(unittest.TestCase):
    def test_separable_tie_midpoint(self):
        s = np.array([10, 20, 30, 100, 110, 120.0])
        y = np.array([1, 1, 1, 0, 0, 0], bool)
        f = r.fit_threshold(s, y)
        # candidates 65 only reaches 1.0; 15, 25, 105, 115 do not -> one best candidate (midpoint of 30 and 100)
        self.assertEqual(f["t"], 65.0)
        self.assertEqual(f["best_balanced_accuracy"], 1.0)
        self.assertTrue(r.predict_threshold(s, f["t"])[:3].all())

    def test_ties_use_midpoint_of_tied_range(self):
        s = np.array([1, 2, 3, 4, 5, 6.0])
        y = np.array([1, 0, 1, 0, 0, 0], bool)
        f = r.fit_threshold(s, y)
        self.assertEqual(f["n_tied"] >= 1, True)
        self.assertAlmostEqual(f["t"], (f["tied_min"] + f["tied_max"]) / 2)

    def test_balanced_not_plain_accuracy(self):
        # 2 volumes (low S), 8 others; plain accuracy would not prefer calling everything "not volume"
        s = np.array([5, 6, 50, 60, 70, 80, 90, 100, 110, 120.0])
        y = np.array([1, 1] + [0] * 8, bool)
        f = r.fit_threshold(s, y)
        self.assertEqual(f["best_balanced_accuracy"], 1.0)

    def test_single_class_refused(self):
        with self.assertRaises(ValueError):
            r.fit_threshold(np.array([1.0, 2.0]), np.array([1, 1], bool))


class TestFamilyB(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.X = np.vstack([rng.normal([0.2, 0.4], 0.08, (12, 2)), rng.normal([0.6, 0.6], 0.15, (60, 2))])
        self.y = np.r_[np.ones(12, bool), np.zeros(60, bool)]

    def test_converges_and_gradient_is_zero(self):
        f = r.fit_logistic(self.X, self.y)
        self.assertTrue(f["converged"])
        theta = np.r_[f["w"], f["b"]]
        n, n1, n0 = len(self.y), 12, 60
        cw = np.where(self.y, n / (2 * n1), n / (2 * n0))
        ypm = np.where(self.y, 1.0, -1.0)
        eps = 1e-6
        for k in range(3):
            e = np.zeros(3)
            e[k] = eps
            g = (r._objective(theta + e, self.X, ypm, cw, 1.0) - r._objective(theta - e, self.X, ypm, cw, 1.0)) / (2 * eps)
            self.assertAlmostEqual(g, 0.0, places=5)

    def test_matches_scipy_minimum(self):
        from scipy.optimize import minimize
        n, n1, n0 = len(self.y), 12, 60
        cw = np.where(self.y, n / (2 * n1), n / (2 * n0))
        ypm = np.where(self.y, 1.0, -1.0)
        res = minimize(lambda t: r._objective(t, self.X, ypm, cw, 1.0), np.zeros(3), method="BFGS",
                       options=dict(gtol=1e-10))
        f = r.fit_logistic(self.X, self.y)
        np.testing.assert_allclose(np.r_[f["w"], f["b"]], res.x, atol=1e-4)

    def test_separable_data_terminates_with_finite_weights(self):
        X = np.array([[0.1, 0.1], [0.2, 0.1], [0.8, 0.9], [0.9, 0.8]])
        y = np.array([1, 1, 0, 0], bool)
        f = r.fit_logistic(X, y)
        self.assertTrue(np.isfinite(f["w"]).all() and f["converged"])
        self.assertTrue(r.predict_logistic(X, f["w"], f["b"]).tolist() == y.tolist())

    def test_balanced_weights_keep_minority_class_called(self):
        f = r.fit_logistic(self.X, self.y)
        pred = r.predict_logistic(self.X, f["w"], f["b"])
        self.assertGreater(pred[self.y].mean(), 0.5)


if __name__ == "__main__":
    unittest.main()
