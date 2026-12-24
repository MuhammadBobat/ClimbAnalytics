"""Tests for validation/usable_takes.py and the usable-take step of known_groups_eval.py (D-059). SYNTHETIC data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "validation")); sys.path.insert(0, str(REPO / "tests"))
import known_groups_eval as kg  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import usable_takes as ut  # noqa: E402
from test_known_groups import synth_joints  # noqa: E402

FPS = 30.0


def with_gap(joints, joint, a, b):
    j = joints[joint]
    pos = list(j.positions)
    for t in range(a, b + 1):
        pos[t] = None
    out = dict(joints)
    out[joint] = type(j)(j.joint_name, pos, j.timestamps, [None if p is not None else "low_confidence" for p in pos], [0.9 if p is not None else 0.1 for p in pos])
    return out


class TestPiece(unittest.TestCase):
    def setUp(self):
        self.j = synth_joints(1, 1.0, n=600)

    def test_full_take_is_one_piece(self):
        r = ut.usable_piece(oh.fill_gaps(self.j), (0, 599), 5.0)
        self.assertEqual((r["status"], r["first"], r["last"], r["share_cropped"]), ("ok", 0, 599, 0.0))

    def test_gap_of_20_is_filled_and_not_cropped(self):
        r = ut.usable_piece(oh.fill_gaps(with_gap(self.j, "left_hip", 300, 319)), (0, 599), 5.0)
        self.assertEqual((r["first"], r["last"]), (0, 599))

    def test_long_trunk_gap_splits_and_longest_piece_is_kept_without_stitching(self):
        r = ut.usable_piece(oh.fill_gaps(with_gap(self.j, "left_shoulder", 200, 239)), (0, 599), 5.0)   # 40 frames > 20: unavailable
        self.assertEqual((r["first"], r["last"]), (240, 599))
        self.assertAlmostEqual(r["share_cropped"], 1 - 360 / 600)

    def test_limb_gap_does_not_crop(self):
        r = ut.usable_piece(oh.fill_gaps(with_gap(self.j, "left_wrist", 100, 300)), (0, 599), 5.0)
        self.assertEqual((r["first"], r["last"]), (0, 599))

    def test_window_is_applied_first(self):
        r = ut.usable_piece(oh.fill_gaps(self.j), (100, 399), 5.0)
        self.assertEqual((r["first"], r["last"], r["n_window"]), (100, 399, 300))

    def test_too_short_piece_is_lost_at_exactly_the_boundary(self):
        f = oh.fill_gaps(self.j)
        self.assertEqual(ut.usable_piece(f, (0, 148), 5.0)["status"], "too_short")     # 149 frames = 4.97 s
        self.assertEqual(ut.usable_piece(f, (0, 149), 5.0)["status"], "ok")            # 150 frames = 5.0 s

    def test_no_usable_frames(self):
        j = self.j
        for n in ("left_hip", "right_hip"):
            j = with_gap(j, n, 0, 599)
        self.assertEqual(ut.usable_piece(oh.fill_gaps(j), (0, 599), 5.0)["status"], "no_usable_frames")

    def test_slice_keeps_lengths_and_does_not_change_input(self):
        f = oh.fill_gaps(self.j)
        s = ut.slice_filled(f, 100, 249)
        self.assertEqual(len(s["left_hip"].positions), 150); self.assertEqual(len(f["left_hip"].positions), 600)
        self.assertEqual(s["left_hip"].positions[0], f["left_hip"].positions[100])


class TestStep(unittest.TestCase):
    def test_usage_report_counts_lost_takes_and_climbers_per_group(self):
        ok = {"status": "ok", "n_window": 100, "share_cropped": 0.1}
        short = {"status": "too_short", "n_window": 100, "share_cropped": 0.9}
        takes = [{"climber": "a", "group": "Novice", "usage": ok}, {"climber": "a", "group": "Novice", "usage": short},
                 {"climber": "b", "group": "Novice", "usage": short}, {"climber": "c", "group": "Late Expert", "usage": ok}]
        r = {x["group"]: x for x in kg.usage_report(takes)}
        self.assertEqual((r["Novice"]["n_takes"], r["Novice"]["n_takes_lost"], r["Novice"]["n_climbers"], r["Novice"]["n_climbers_lost"]), (3, 2, 2, 1))
        self.assertAlmostEqual(r["Novice"]["mean_share_cropped"], (0.1 + 0.9 + 0.9) / 3)
        self.assertEqual(r["Late Expert"]["n_climbers_lost"], 0)

    def test_evaluate_ignores_lost_takes_and_reports_spread_plateau_counts_and_zero_share(self):
        cfg = {"primary": {"threshold_z": 1.0, "min_state_duration_s": 0.2}, "plateau_grid": {"primary": {"displacement_torso": 0.5, "min_duration_s": 1.0}}}
        def take(c, g, v):
            return {"climber": c, "group": g, "usage": {"status": "ok"}, "measures": {("plateau", 0.5, 1.0): {"n_plateaus": v}}}
        takes = [take("a", "Novice", 0.0), take("a", "Novice", 4.0), take("b", "Early Expert", 0.0), take("c", "Intermediate Expert", 2.0),
                 take("d", "Late Expert", 6.0), {"climber": "z", "group": "Novice", "usage": {"status": "too_short"}}]
        rows = kg.evaluate(takes, cfg)
        r = rows[0]
        self.assertEqual(r["n_climbers"], 4)                               # the lost take's climber is absent
        self.assertEqual(r["within_climber_range_median"], 4.0)            # climber a: 0 and 4
        self.assertAlmostEqual(r["share_climbers_zero"], 0.25)             # b only (a's median is 2)
        self.assertTrue(r["primary"])

    def test_config_must_carry_usable_take_parameters(self):
        import json, shutil, subprocess, tempfile
        d = Path(tempfile.mkdtemp())
        try:
            subprocess.run(["git", "-C", str(d), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(d), "config", "user.email", "t@t"], check=True)
            subprocess.run(["git", "-C", str(d), "config", "user.name", "t"], check=True)
            subprocess.run(["git", "-C", str(d), "config", "core.hooksPath", "/dev/null"], check=True)
            cfg = json.loads((REPO / "validation/known_groups_config.json").read_text())
            del cfg["usable_take"]
            (d / "c.json").write_text(json.dumps(cfg))
            subprocess.run(["git", "-C", str(d), "add", "c.json"], check=True)
            subprocess.run(["git", "-C", str(d), "commit", "-q", "-m", "c"], check=True)
            with self.assertRaises(kg.NotPreregistered):
                kg.check_config(d / "c.json", d)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_committed_config_has_the_author_values(self):
        import json
        c = json.loads((REPO / "validation/known_groups_config.json").read_text())
        self.assertEqual(c["primary"], {**c["primary"], "threshold_z": 1.0, "min_state_duration_s": 0.2})
        self.assertEqual(c["grid"]["threshold_z"], [0.5, 1.0, 1.5, 2.0, 2.5, 3.0])
        self.assertEqual(c["grid"]["min_state_duration_s"], [None, 0.1, 0.2, 0.3, 0.5])
        pg = c["plateau_grid"]
        self.assertEqual((pg["displacement_torso"], pg["min_duration_s"]), ([0.25, 0.35, 0.5, 1.0], [1.0, 2.0, 3.0, 5.0]))
        self.assertEqual((pg["primary"]["displacement_torso"], pg["primary"]["min_duration_s"]), (0.35, 3.0))
        self.assertEqual((c["usable_take"]["min_piece_s"], c["usable_take"]["min_takes_per_climber"]), (5.0, 1))


if __name__ == "__main__":
    unittest.main()
