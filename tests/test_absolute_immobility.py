"""Tests for absolute_immobility.py (DECISIONS.md D-036). Synthetic and deterministic, unittest style.

TEST_DISPLACEMENT_TORSO and TEST_MIN_DURATION_S are TEST-ONLY values chosen to make the synthetic plateaus exact;
they are NOT project values (PLATEAU_DISPLACEMENT_TORSO and PLATEAU_MIN_DURATION_S stay None, CLAUDE.md rule 9).
"""

from __future__ import annotations

import copy
import math
import unittest

import absolute_immobility as ai
from metrics import GAP_EXCLUDED, GAP_LOW_CONFIDENCE, JointSeries
from occlusion_handling import FilledJoint, Flag

FPS = 30.0
TORSO_PX = 200.0
TEST_DISPLACEMENT_TORSO = 0.04   # TEST-ONLY
TEST_MIN_DURATION_S = 10 / FPS   # TEST-ONLY: ten frame intervals


def jitter(t, k):
    return 1e-4 * math.sin(1.7 * t + k)


def make_filled(n, pelvis_x, scale=1.0, shift=(0.0, 0.0), flags=None, reasons=None):
    """Trunk joints only. pelvis_x(t) -> pelvis x in px at scale 1; shoulders sit TORSO_PX above the hips.
    flags / reasons: optional {joint: {frame: Flag}} / {joint: {frame: reason}} overrides."""
    base = {"left_hip": (-20.0, 0.0), "right_hip": (20.0, 0.0),
            "left_shoulder": (-30.0, -TORSO_PX), "right_shoulder": (30.0, -TORSO_PX)}
    flags, reasons = flags or {}, reasons or {}
    out = {}
    for k, (bx, by) in base.items():
        pos, fl, rs = [], [], []
        for t in range(n):
            x = (pelvis_x(t) + bx + jitter(t, len(k))) * scale + shift[0]
            y = (300.0 + by + jitter(t, len(k) + 0.5)) * scale + shift[1]
            f = flags.get(k, {}).get(t, Flag.OBSERVED)
            p = (x, y) if f in (Flag.OBSERVED, Flag.TIER2) else None
            pos.append(p)
            fl.append(f)
            rs.append(None if f == Flag.OBSERVED else reasons.get(k, {}).get(t, GAP_LOW_CONFIDENCE))
        raw_pos = [p if f == Flag.OBSERVED else None for p, f in zip(pos, fl)]
        raw = JointSeries(k, raw_pos, [t / FPS for t in range(n)], rs, [0.9] * n)
        out[k] = FilledJoint(k, raw, pos, fl, [None] * n, [None] * n)
    return out


def moving(step_px):
    return lambda t: 100.0 + step_px * t


def still(t):
    return 100.0


def still_then_move(t):
    """Frames 0-29 still, 30-59 moving 5 px per frame, 60-99 still."""
    if t < 30:
        return 100.0
    if t < 60:
        return 100.0 + 5.0 * (t - 29)
    return 100.0 + 5.0 * 30


class TestTorsoAndSpeed(unittest.TestCase):
    def test_torso_length_and_spread(self):
        tl = ai.torso_length(make_filled(50, still))
        self.assertEqual(tl.status, ai.TORSO_OK)
        self.assertEqual(tl.n_frames, 50)
        self.assertAlmostEqual(tl.median_px, TORSO_PX, places=2)
        self.assertLess(tl.iqr_fraction, 1e-5)

    def test_moving_pelvis_known_speed(self):
        ps = ai.pelvis_speed(make_filled(60, moving(5.0)))
        expected = 5.0 * FPS / TORSO_PX          # 0.75 torso lengths per second
        for t in range(1, 60):
            self.assertAlmostEqual(ps.speed[t], expected, places=4)
        self.assertIsNone(ps.speed[0])
        self.assertEqual(ps.reason[0], "first_frame")

    def test_still_pelvis_near_zero(self):
        ps = ai.pelvis_speed(make_filled(60, still))
        self.assertLess(max(s for s in ps.speed if s is not None), 1e-3)

    def test_scale_and_translation_invariance(self):
        a = ai.pelvis_speed(make_filled(100, still_then_move))
        b = ai.pelvis_speed(make_filled(100, still_then_move, scale=2.5, shift=(400.0, -90.0)))
        for sa, sb in zip(a.speed, b.speed):
            self.assertEqual(sa is None, sb is None)
            if sa is not None:
                self.assertAlmostEqual(sa, sb, places=9)

    def test_same_motion_twice_the_scale_same_summary(self):
        a = ai.speed_summary(make_filled(100, still_then_move))
        b = ai.speed_summary(make_filled(100, still_then_move, scale=2.0))
        for k in ("median", "mean", "p25", "p75", "p90", "path_over_duration"):
            self.assertAlmostEqual(a[k], b[k], places=9, msg=k)
        self.assertEqual(a["n_observed_steps"], b["n_observed_steps"])
        self.assertAlmostEqual(b["torso_median_px"], 2.0 * a["torso_median_px"], places=6)

    def test_summary_values(self):
        s = ai.speed_summary(make_filled(60, moving(5.0)))
        self.assertAlmostEqual(s["median"], 0.75, places=4)
        self.assertAlmostEqual(s["path_over_duration"], 0.75, places=4)
        self.assertEqual(s["n_observed_steps"], 59)
        self.assertEqual(s["share_steps_filled"], 0.0)


class TestGaps(unittest.TestCase):
    def test_gap_not_bridged(self):
        fl = {"left_hip": {t: Flag.UNAVAILABLE for t in range(20, 25)}}
        ps = ai.pelvis_speed(make_filled(60, moving(5.0), flags=fl))
        for t in range(20, 26):
            self.assertIsNone(ps.speed[t])
        self.assertEqual(ps.reason[20], "unavailable")
        self.assertEqual(ps.reason[25], "unavailable")     # step 24 -> 25 touches the gap
        self.assertIsNotNone(ps.speed[26])

    def test_tier3_and_excluded_not_bridged(self):
        fl = {"right_hip": {10: Flag.TIER3}, "left_hip": {30: Flag.UNAVAILABLE}}
        fl["right_hip"][30] = Flag.UNAVAILABLE
        fl["left_hip"][40] = Flag.TIER1
        rs = {"left_hip": {30: GAP_EXCLUDED}}
        ps = ai.pelvis_speed(make_filled(60, moving(5.0), flags=fl, reasons=rs))
        self.assertEqual(ps.reason[10], "tier3")
        self.assertEqual(ps.reason[11], "tier3")
        self.assertEqual(ps.reason[30], "excluded")
        self.assertEqual(ps.reason[40], "tier1_legacy")
        self.assertIsNone(ps.speed[41])

    def test_filled_steps_flagged_and_not_in_summary(self):
        fl = {"left_hip": {t: Flag.TIER2 for t in range(20, 23)}}
        f = make_filled(60, moving(5.0), flags=fl)
        ps = ai.pelvis_speed(f)
        for t in range(20, 24):
            self.assertEqual(ps.step_provenance[t], "filled")
            self.assertIsNone(ps.speed[t])
        s = ai.speed_summary(f)
        self.assertEqual(s["n_filled_steps"], 4)
        self.assertEqual(s["n_observed_steps"], 55)
        self.assertAlmostEqual(s["share_steps_filled"], 4 / 59)

    def test_too_few_frames(self):
        fl = {"left_shoulder": {t: Flag.UNAVAILABLE for t in range(1, 40)}}
        f = make_filled(40, moving(5.0), flags=fl)
        tl = ai.torso_length(f)
        self.assertEqual(tl.status, ai.TORSO_TOO_FEW)
        self.assertEqual(tl.n_frames, 1)
        self.assertIsNone(tl.median_px)
        ps = ai.pelvis_speed(f)
        self.assertTrue(all(s is None for s in ps.speed))
        self.assertEqual(ps.reason[5], "torso_too_few_frames")
        s = ai.speed_summary(f)
        self.assertIsNone(s["median"])
        self.assertEqual(s["torso_status"], ai.TORSO_TOO_FEW)
        self.assertEqual(ai.plateau_stops(f, TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S).status,
                         "torso_too_few_frames")


class TestPlateaus(unittest.TestCase):
    def test_placeholders_none(self):
        self.assertIsNone(ai.PLATEAU_DISPLACEMENT_TORSO)
        self.assertIsNone(ai.PLATEAU_MIN_DURATION_S)
        r = ai.plateau_stops(make_filled(100, still_then_move))
        self.assertEqual(r.status, "placeholders_not_set")
        self.assertEqual(r.plateaus, [])
        self.assertIn("PLATEAU_DISPLACEMENT_TORSO", r.reason)
        self.assertIn("PLATEAU_MIN_DURATION_S", r.reason)
        self.assertIsNone(r.total_s)
        r2 = ai.plateau_stops(make_filled(100, still_then_move), TEST_DISPLACEMENT_TORSO, None)
        self.assertEqual(r2.status, "placeholders_not_set")

    def test_expected_plateaus(self):
        r = ai.plateau_stops(make_filled(100, still_then_move), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual(r.status, "ok")
        # step 5 px = 0.025 torso; with the 0.04 box one moving step joins a still run, two do not:
        # frame 30 joins the first run; frame 58 (one step before the still end) starts the second
        self.assertEqual([(a, b) for a, b, _ in r.plateaus], [(0, 30), (58, 99)])
        self.assertAlmostEqual(r.plateaus[0][2], 31 / FPS)
        self.assertAlmostEqual(r.plateaus[1][2], 42 / FPS)   # clip end: median interval added
        self.assertAlmostEqual(r.total_s, 73 / FPS)
        self.assertAlmostEqual(r.share_of_clip, 73 / 100)

    def test_duration_boundary(self):
        # a still run of exactly 10 frames (= TEST_MIN_DURATION_S) is kept; 9 frames is not
        def f10(t):
            return 100.0 if 20 <= t < 30 else 100.0 + 20.0 * t
        def f9(t):
            return 100.0 if 20 <= t < 29 else 100.0 + 20.0 * t
        r10 = ai.plateau_stops(make_filled(60, f10), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        r9 = ai.plateau_stops(make_filled(60, f9), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual([(a, b) for a, b, _ in r10.plateaus], [(20, 29)])
        self.assertEqual(r9.plateaus, [])

    def test_unknown_frame_breaks_plateau(self):
        fl = {"right_hip": {50: Flag.UNAVAILABLE}}
        r = ai.plateau_stops(make_filled(100, still, flags=fl), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual([(a, b) for a, b, _ in r.plateaus], [(0, 49), (51, 99)])
        whole = ai.plateau_stops(make_filled(100, still), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual([(a, b) for a, b, _ in whole.plateaus], [(0, 99)])

    def test_plateaus_scale_invariant(self):
        a = ai.plateau_stops(make_filled(100, still_then_move), TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        b = ai.plateau_stops(make_filled(100, still_then_move, scale=2.0, shift=(50.0, 50.0)),
                             TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual(a.plateaus, b.plateaus)


class TestIntegrity(unittest.TestCase):
    def test_input_not_modified_and_deterministic(self):
        f = make_filled(100, still_then_move, flags={"left_hip": {40: Flag.TIER2}})
        before = copy.deepcopy({k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()})
        s1, s2 = ai.speed_summary(f), ai.speed_summary(f)
        p1 = ai.plateau_stops(f, TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        p2 = ai.plateau_stops(f, TEST_DISPLACEMENT_TORSO, TEST_MIN_DURATION_S)
        self.assertEqual({k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()}, before)
        self.assertEqual(s1, s2)
        self.assertEqual(p1.plateaus, p2.plateaus)

    def test_missing_joint_raises(self):
        f = make_filled(20, still)
        del f["left_shoulder"]
        with self.assertRaises(KeyError):
            ai.speed_summary(f)


if __name__ == "__main__":
    unittest.main()
