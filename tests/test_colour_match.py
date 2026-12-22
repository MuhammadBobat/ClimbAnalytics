"""Tests for evaluation/0.5.5/colour_match.py and the shared hue functions in hold_detection.py (D-017c).
Synthetic numbers and synthetic images only; no photo data."""
import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evaluation" / "0.5.5"))
import colour_match as cm  # noqa: E402
import hold_detection as hd  # noqa: E402


def G(folder, gid, hue, s=200.0, v=180.0):
    return dict(folder=folder, group_id=gid, cls=cm.CLASS_MAP[folder], hue=hue, s=s, v=v, n_photos=1)


def toy_groups():
    gs = []
    for i, h in enumerate([58, 60, 62]):
        gs.append(G("green", f"g{i}", h))
    for i, h in enumerate([108, 110, 112]):
        gs.append(G("blue", f"b{i}", h))
    for i, h in enumerate([175, 178, 2, 5]):  # pink and red across 0/180
        gs.append(G("pink" if i < 2 else "red", f"p{i}", h))
    for i, (s, v) in enumerate([(10, 220), (20, 230), (25, 210)]):
        gs.append(G("white", f"w{i}", 40 + 30 * i, s=s, v=v))  # white hue is noise
    return gs


class TestHue(unittest.TestCase):
    def test_wraparound_mean(self):
        self.assertAlmostEqual(cm.circ_mean([178, 2]), 0.0, places=6)
        self.assertAlmostEqual(cm.circ_mean([175, 5]), 0.0, places=6)
        self.assertAlmostEqual(np.median([178, 2, 179]), 178)  # the plain median the runtime used
        self.assertAlmostEqual(cm.circ_dist(178, 2), 4.0)

    def test_runtime_matches_calibration_pixel_set(self):
        import cv2
        img = np.zeros((60, 80, 3), np.uint8)
        img[:] = (30, 200, 40)
        img[10:50, 10:70] = (20, 20, 220)  # red-ish block
        poly = [(10, 10), (69, 10), (69, 49), (10, 49)]
        a = hd.sample_hsv_stats(img, poly)
        b = cm.photo_values(img, poly, hd.DEFAULT_MASK_ERODE_PX)
        self.assertEqual((a["hue"], a["s"], a["v"], a["sample_px"]), (b["hue"], b["s"], b["v"], b["sample_px"]))
        n, n_er, fb, _, sample = hd.compute_mask_pixel_counts(img.shape, poly, hd.DEFAULT_MASK_ERODE_PX)
        self.assertEqual(b["sample_px"], int(sample.sum()))


class TestFit(unittest.TestCase):
    def test_pink_red_merged_and_band(self):
        gs = cm.group_values([dict(folder=g["folder"], group_id=g["group_id"], hue=g["hue"], s=g["s"], v=g["v"])
                              for g in toy_groups()])
        self.assertEqual({g["cls"] for g in gs}, {"green", "blue", "pink_red", "white"})
        self.assertEqual(cm.CLASS_BAND["pink_red"], "V2-V5")
        rule = cm.fit_rule(gs, True)
        self.assertEqual(cm.classify(rule, 179.0, 200, 180), "pink_red")
        self.assertEqual(cm.classify(rule, 1.0, 200, 180), "pink_red")

    def test_nearest_radius_unassigned(self):
        rule = cm.fit_rule(toy_groups(), True)
        self.assertEqual(cm.classify(rule, 60, 200, 180), "green")
        self.assertEqual(cm.classify(rule, 110, 200, 180), "blue")
        self.assertEqual(cm.classify(rule, 85, 200, 180), cm.UNASSIGNED)  # far from every reference

    def test_logo_radius_is_largest_leave_one_out_distance(self):
        gs = [G("green", f"g{i}", h) for i, h in enumerate([50, 60, 80])]
        rule = cm.fit_rule(gs, False)
        # leave 80 out: mean 55 -> 25; leave 50 out: mean 70 -> 20; leave 60 out: mean 65 -> 15
        self.assertAlmostEqual(rule["r"]["green"], 25.0, places=6)

    def test_single_group_class_radius_zero_and_flagged(self):
        rule = cm.fit_rule([G("green", "g0", 60), G("blue", "b0", 110), G("blue", "b1", 112)], False)
        self.assertEqual(rule["r"]["green"], 0.0)
        self.assertIn("green", rule["single_group_classes"])

    def test_logo_refits_everything_without_group(self):
        gs = toy_groups()
        rows = cm.logo(gs, True)
        self.assertEqual(len(rows), len(gs))
        self.assertTrue(all(r["outcome"] in ("correct", "wrong class", "unassigned") for r in rows))
        # an odd group that stretches the radius must still be unassigned when left out
        odd = gs + [G("green", "far", 95)]
        r = [x for x in cm.logo(odd, True) if x["group_id"] == "far"][0]
        self.assertEqual(r["outcome"], "unassigned")


class TestGate(unittest.TestCase):
    def test_gate_branches(self):
        rule = cm.fit_rule(toy_groups(), True)
        self.assertGreater(rule["s_star"], 25)
        self.assertLess(rule["s_star"], 200)
        self.assertEqual(rule["v_star"], 210)  # smallest white group V
        self.assertEqual(cm.classify(rule, 60, 15, 225), "white")  # achromatic and bright
        self.assertEqual(cm.classify(rule, 60, 15, 150), cm.UNASSIGNED)  # achromatic, dark: grey or black
        self.assertEqual(cm.classify(rule, 60, 200, 225), "green")  # chromatic: hue branch, white is not a hue class

    def test_saturation_cut_separable(self):
        t, info = cm.best_saturation_cut([10.0, 20.0], [100.0, 200.0, 300.0])
        self.assertEqual(info["balanced_accuracy"], 1.0)
        self.assertEqual(info["n_tied"], 1)
        self.assertEqual(t, 60.0)  # midpoint of 20 and 100

    def test_saturation_cut_tie_midpoint(self):
        # whites 10, 30; others 20, 40: cuts 15 and 35 both give 0.75, cut 25 gives 0.5
        t, info = cm.best_saturation_cut([10.0, 30.0], [20.0, 40.0])
        self.assertEqual((info["n_tied"], info["tied_lo"], info["tied_hi"]), (2, 15.0, 35.0))
        self.assertEqual(t, 25.0)

    def test_no_gate_keeps_white_as_hue_class(self):
        rule = cm.fit_rule(toy_groups(), False)
        self.assertIn("white", rule["mu"])
        self.assertNotIn("s_star", rule)

    def test_saturation_cut_needs_both_classes(self):
        with self.assertRaises(ValueError):
            cm.best_saturation_cut([], [1.0])


if __name__ == "__main__":
    unittest.main()
