"""Tests for moves.py (job 5) on synthetic contact data only: no footage, no model, no keypoint file.

Timelines are built as hold_contact.FrameContact lists and turned into events by the hold layer's own
events_from_timeline, so the move builder is tested on the real output format. The hold layer's own minimum
duration is set to 0 here (test-only) so the 0.5 s rule under test is the move builder's. REGRIP and the peak
settings below are TEST-ONLY values (REGRIP equals the project's 0.5 s; the peak settings stay None in the project,
DECISIONS.md D-072/D-073)."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hold_contact as hc  # noqa: E402
import moves as mv  # noqa: E402

FPS = 10
REGRIP = 0.5              # passed explicitly; equal to moves.REGRIP_MAX_GAP_S
U = "U"                   # unknown (tier 3) frames in a spec

HOLDS = {"T": (100, 50), "B": (100, 150), "A": (100, 250), "C": (200, 250), "D": (0, 250),
         "S1": (80, 400), "S2": (120, 400), "F3": (60, 550), "F1": (80, 600), "F2": (120, 600)}


def sq(cx, cy, s=10):
    return [(cx - s, cy - s), (cx + s, cy - s), (cx + s, cy + s), (cx - s, cy + s)]


LAYOUT = hc.build_layout([(0, sq(*c), (0, 0, 1, 1), 0.9, 0) for c in HOLDS.values()], {0: "hold"}, {})
ID = {name: next(h.hold_id for h in LAYOUT if h.centroid == (float(x), float(y))) for name, (x, y) in HOLDS.items()}


def frames(spec, n):
    """spec: list of (state, seconds); state = hold name, None (on no hold) or U (unknown). Padded with None."""
    out = []
    for state, sec in spec:
        k = int(round(sec * FPS))
        if state == U:
            out += [hc.FrameContact(None, "unknown", "tier3")] * k
        else:
            out += [hc.FrameContact(None if state is None else ID[state], "observed")] * k
    if len(out) > n:
        raise ValueError("spec longer than the clip")
    return out + [hc.FrameContact(None, "observed")] * (n - len(out))


def clip(seconds, lw, rw, la=(("F1", 99),), ra=(("F2", 99),)):
    """Returns (events, timeline, timestamps). Feet default to F1 / F2 for the whole clip."""
    n = int(round(seconds * FPS))
    ts = [i / FPS for i in range(n)]
    tl = {"left_wrist": frames(lw, n), "right_wrist": frames(rw, n),
          "left_ankle": frames([(s, min(d, seconds)) for s, d in la], n),
          "right_ankle": frames([(s, min(d, seconds)) for s, d in ra], n)}
    events, _ = hc.events_from_timeline(LAYOUT, tl, ts, min_duration_s=0.0)   # test-only floor
    return events, tl, ts


def build(events, tl, ts, **kw):
    kw.setdefault("regrip_max_gap_s", REGRIP)
    return mv.build_moves(events, tl, ts, **kw)


def hand_moves(m):
    return [r for r in m.hands_only() if r.kind == mv.MOVE]


class TestSettings(unittest.TestCase):
    def test_unset_regrip_is_refused(self):
        e, tl, ts = clip(5, [("S1", 5)], [("S2", 5)])
        with self.assertRaises(ValueError):
            mv.build_moves(e, tl, ts, regrip_max_gap_s=None)

    def test_default_regrip_is_the_project_setting(self):
        e, tl, ts = clip(8, [("A", 3), (None, 0.5), ("A", 4.5)], [("S2", 8)])
        m = mv.build_moves(e, tl, ts)          # default 0.5 s: a 0.5 s gap is a re-grip
        self.assertEqual(m.stats["regrips"]["left_wrist"], 1)
        self.assertEqual(m.settings["regrip_max_gap_s"], 0.5)

    def test_placeholders_stay_none(self):
        self.assertEqual(mv.REGRIP_MAX_GAP_S, 0.5)
        self.assertIsNone(mv.PEAK_SMOOTHING_S)
        self.assertIsNone(mv.PEAK_MIN_HEIGHT)
        self.assertEqual(mv.MIN_CONTACT_S, 0.5)
        self.assertEqual(mv.FOOT_RESET_MAX_GAP_S, 2.0)
        self.assertEqual((mv.PAUSE_MIN_S, mv.PAUSE_HIP_BOX_TORSO), (3.0, 0.35))

    def test_nothing_is_displayable(self):
        e, tl, ts = clip(5, [("S1", 5)], [("S2", 5)])
        self.assertFalse(build(e, tl, ts).display_allowed)

    def test_inputs_not_modified(self):
        e, tl, ts = clip(10, [("S1", 3), (None, 0.5), ("A", 6.5)], [("S2", 10)])
        e0, tl0, ts0 = copy.deepcopy(e), copy.deepcopy(tl), list(ts)
        build(e, tl, ts)
        self.assertEqual((e, tl, ts), (e0, tl0, ts0))


class TestMoves(unittest.TestCase):
    def test_simple_move_dwell_and_flight(self):
        m = build(*clip(10, [("S1", 3), (None, 0.5), ("A", 6.5)], [("S2", 10)]))
        (r,) = hand_moves(m)
        self.assertEqual((r.limb, r.from_hold, r.to_hold, r.number), ("left_wrist", ID["S1"], ID["A"], 1))
        self.assertAlmostEqual(r.dwell_s, 3.0)
        self.assertAlmostEqual(r.flight_s, 0.5)
        self.assertEqual(r.flags, ())

    def test_hand_match_is_a_move(self):
        m = build(*clip(10, [("S1", 3), (None, 0.5), ("B", 6.5)], [("S2", 5), (None, 0.4), ("B", 4.6)]))
        l, r = hand_moves(m)
        self.assertNotIn(mv.MATCH, l.flags)
        self.assertIn(mv.MATCH, r.flags)
        self.assertEqual((l.number, r.number), (1, 2))
        self.assertAlmostEqual(r.dwell_s, 5.0)
        self.assertAlmostEqual(r.flight_s, 0.4)

    def test_regrip_is_not_a_move_and_time_on_hold_keeps_running(self):
        m = build(*clip(10, [("A", 3), (None, 0.3), ("A", 2.7), (None, 0.5), ("B", 3.5)], [("S2", 10)]))
        (r,) = hand_moves(m)
        self.assertEqual((r.from_hold, r.to_hold), (ID["A"], ID["B"]))
        self.assertAlmostEqual(r.dwell_s, 6.0)                 # 0 to 6 s, through the re-grip
        self.assertEqual(m.stats["regrips"]["left_wrist"], 1)
        self.assertEqual(len(m.contacts["left_wrist"]), 2)

    def test_regrip_boundary(self):
        at = build(*clip(8, [("A", 3), (None, 0.5), ("A", 4.5)], [("S2", 8)]))
        self.assertEqual(hand_moves(at), [])                    # a gap equal to the limit is a re-grip
        over = build(*clip(8, [("A", 3), (None, 0.6), ("A", 4.4)], [("S2", 8)]))
        (r,) = hand_moves(over)
        self.assertIn(mv.SAME_HOLD, r.flags)                    # above the limit: a move back onto the same hold

    def test_dynamic_move_both_hands_off(self):
        m = build(*clip(10, [("A", 4), (None, 0.6), ("C", 5.4)], [("S2", 4.2), (None, 0.5), ("D", 5.3)]))
        rows = hand_moves(m)
        self.assertEqual(len(rows), 2)                          # two moves, one per hand
        self.assertTrue(all(mv.BOTH_HANDS_OFF in r.flags for r in rows))
        self.assertEqual([r.number for r in rows], [1, 2])

    def test_one_hand_fast_move_is_not_both_hands_off(self):
        m = build(*clip(10, [("A", 4), (None, 0.2), ("C", 5.8)], [("S2", 10)]))
        (r,) = hand_moves(m)
        self.assertNotIn(mv.BOTH_HANDS_OFF, r.flags)

    def test_brief_touch_is_discarded(self):
        m = build(*clip(10, [("A", 3), (None, 0.2), ("B", 0.3), (None, 0.2), ("C", 6.3)], [("S2", 10)]))
        (r,) = hand_moves(m)
        self.assertEqual((r.from_hold, r.to_hold), (ID["A"], ID["C"]))
        self.assertAlmostEqual(r.flight_s, 0.7)
        self.assertEqual(m.stats["short_contacts_dropped"], 1)

    def test_touch_of_exactly_half_a_second_is_kept(self):
        m = build(*clip(10, [("A", 3), (None, 0.2), ("B", 0.5), (None, 0.2), ("C", 6.1)], [("S2", 10)]))
        self.assertEqual([r.to_hold for r in hand_moves(m)], [ID["B"], ID["C"]])

    def test_brief_touch_elsewhere_does_not_hide_a_regrip(self):
        # A, 0.1 off, B 0.2 (dropped), 0.1 off, A: after the drop the gap on A is 0.4 s <= limit, a re-grip
        m = build(*clip(10, [("A", 3), (None, 0.1), ("B", 0.2), (None, 0.1), ("A", 6.6)], [("S2", 10)]))
        self.assertEqual(hand_moves(m), [])
        self.assertEqual(m.stats["regrips"]["left_wrist"], 1)

    def test_both_hands_never_leave_the_start(self):
        m = build(*clip(10, [("S1", 10)], [("S2", 10)]))
        self.assertEqual(m.hands_only(), [])
        self.assertEqual(m.climb_start, dict(status="ok", time_s=0.0))
        self.assertEqual(m.first_movement["status"], "no_move_to_a_new_hold")

    def test_feet_move_while_hands_stay(self):
        m = build(*clip(10, [("S1", 10)], [("S2", 10)], la=(("F1", 3), (None, 0.5), ("F3", 6.5))))
        self.assertEqual(m.hands_only(), [])
        (r,) = m.hands_and_feet()
        self.assertEqual((r.limb, r.kind, r.number), ("left_ankle", mv.MOVE, None))
        self.assertIn(mv.LOWER_RELIABILITY, r.flags)
        self.assertEqual((m.first_movement["limb"], m.first_movement["release_s"]), ("left_ankle", 3.0))

    def test_foot_reset_1_9_s_is_one(self):
        m = build(*clip(10, [("S1", 10)], [("S2", 10)], la=(("F1", 3), (None, 1.9), ("F1", 5.1))))
        (r,) = m.hands_and_feet()
        self.assertEqual((r.kind, r.number), (mv.FOOT_RESET, None))
        self.assertAlmostEqual(r.flight_s, 1.9)
        self.assertIn(mv.LOWER_RELIABILITY, r.flags)

    def test_foot_reset_2_1_s_is_not(self):
        m = build(*clip(10, [("S1", 10)], [("S2", 10)], la=(("F1", 3), (None, 2.1), ("F1", 4.9))))
        (r,) = m.hands_and_feet()
        self.assertEqual(r.kind, mv.MOVE)
        self.assertIn(mv.SAME_HOLD, r.flags)
        self.assertIsNone(r.number)

    def test_unknown_gap_on_same_hold_is_not_guessed(self):
        m = build(*clip(10, [("A", 3), (U, 0.3), ("A", 6.7)], [("S2", 10)]))
        (r,) = m.hands_only()
        self.assertEqual((r.kind, r.number), (mv.UNKNOWN_GAP, None))
        self.assertEqual(m.stats["regrips"]["left_wrist"], 0)   # never merged across unknown frames

    def test_unknown_in_flight_is_flagged(self):
        m = build(*clip(10, [("A", 3), (U, 0.4), ("B", 6.6)], [("S2", 10)]))
        (r,) = hand_moves(m)
        self.assertIn(mv.UNKNOWN_IN_FLIGHT, r.flags)

    def test_one_list_in_time_order_with_views(self):
        m = build(*clip(12, [("S1", 3), (None, 0.5), ("A", 8.5)], [("S2", 6), (None, 0.5), ("B", 5.5)],
                        la=(("F1", 4), (None, 0.5), ("F3", 7.5))))
        rows = m.hands_and_feet()
        self.assertEqual([r.limb for r in rows], ["left_wrist", "left_ankle", "right_wrist"])
        self.assertEqual([r.number for r in rows], [1, None, 2])
        self.assertEqual([r.limb for r in m.hands_only()], ["left_wrist", "right_wrist"])

    def test_events_on_a_volume_are_grasps(self):
        layout = LAYOUT + [hc.Hold(99, "volume", sq(300, 300, 40), 0.9, 0, (300.0, 300.0), 6400.0)]
        n = 100
        ts = [i / FPS for i in range(n)]
        lw = frames([("S1", 3), (None, 0.5)], n)
        lw[35:] = [hc.FrameContact(99, "observed")] * (n - 35)
        tl = {"left_wrist": lw, "right_wrist": frames([("S2", 10)], n), "left_ankle": frames([("F1", 10)], n),
              "right_ankle": frames([("F2", 10)], n)}
        e, _ = hc.events_from_timeline(layout, tl, ts, min_duration_s=0.0)
        (r,) = hand_moves(build(e, tl, ts))
        self.assertEqual((r.to_hold, r.to_class), (99, "volume"))


class TestStartAndFinish(unittest.TestCase):
    def test_missing_start(self):
        m = build(*clip(10, [("S1", 3), (None, 0.5), ("A", 6.5)], [("S2", 10)], ra=((None, 10),)))
        self.assertEqual(m.climb_start["status"], "no_frame_with_hands_and_feet_on_holds")
        self.assertIsNone(m.climb_start["time_s"])
        self.assertEqual(m.first_movement["status"], "no_climb_start")
        self.assertEqual(hand_moves(m)[0].number, 1)            # moves still listed; nothing flagged before start
        self.assertEqual(mv.pauses(m, *clip(10, [("S1", 10)], [("S2", 10)])[1:], [(0, 0)] * 100, 100.0)["status"],
                         "no_climb_start")

    def test_start_when_the_last_foot_lands_and_earlier_moves_are_not_numbered(self):
        m = build(*clip(12, [("S1", 0.5), (None, 0.5), ("A", 3), (None, 0.5), ("B", 7.5)], [("S2", 12)],
                        ra=((None, 2), ("F2", 10))))
        self.assertAlmostEqual(m.climb_start["time_s"], 2.0)
        first, second = hand_moves(m)
        self.assertIn(mv.BEFORE_CLIMB_START, first.flags)
        self.assertIsNone(first.number)
        self.assertEqual(second.number, 1)
        self.assertEqual(m.first_movement["release_s"], 4.0)

    def test_first_movement_can_coincide_with_start(self):
        # the last foot lands at 2.0 s and the left hand leaves one frame later: two events, 0.1 s apart
        m = build(*clip(10, [("S1", 2.1), (None, 0.5), ("A", 7.4)], [("S2", 10)], ra=((None, 2), ("F2", 8))))
        self.assertEqual(m.climb_start["time_s"], 2.0)
        self.assertAlmostEqual(m.first_movement["gap_from_start_s"], 0.1)

    def test_reached_the_top_hold(self):
        m = build(*clip(12, [("B", 3), (None, 0.5), ("T", 8.5)], [("A", 5), (None, 0.5), ("T", 6.5)]))
        res = mv.reached_the_top_hold(m, LAYOUT, [ID["A"], ID["B"], ID["T"]])
        self.assertEqual(res, dict(status="reached_the_top_hold", hold_id=ID["T"], time_s=5.5))

    def test_top_hold_with_one_hand_is_not_reached(self):
        m = build(*clip(12, [("B", 3), (None, 0.5), ("T", 8.5)], [("A", 12)]))
        self.assertEqual(mv.reached_the_top_hold(m, LAYOUT, [ID["A"], ID["B"], ID["T"]])["status"], "not_reached")
        self.assertEqual(mv.reached_the_top_hold(m, LAYOUT, [])["status"], "no_route")


def hips_still_then_moving(n, t_move, torso=100.0):
    """Hip centre fixed until t_move, then moving 1 torso length per second sideways."""
    return [(500.0, 300.0) if i / FPS < t_move else (500.0 + (i / FPS - t_move) * torso, 300.0) for i in range(n)]


class TestPauses(unittest.TestCase):
    def _run(self, release_s, seconds=10):
        e, tl, ts = clip(seconds, [("A", release_s), (None, 0.5), ("B", seconds - release_s - 0.5)], [("S2", seconds)])
        m = build(e, tl, ts)
        return mv.pauses(m, tl, ts, hips_still_then_moving(len(ts), release_s), 100.0)

    def test_hand_move_at_2_9_s_breaks_it(self):
        self.assertEqual(self._run(2.9)["pauses"], [])

    def test_hand_move_at_3_0_s_leaves_a_pause(self):
        (p,) = self._run(3.0)["pauses"]
        self.assertEqual((p["first_frame"], p["last_frame"]), (0, 29))
        self.assertAlmostEqual(p["duration_s"], 3.0)

    def test_hips_leaving_the_box_end_it(self):
        e, tl, ts = clip(10, [("S1", 10)], [("S2", 10)])
        m = build(e, tl, ts)
        (p,) = mv.pauses(m, tl, ts, hips_still_then_moving(len(ts), 3.5), 100.0)["pauses"]
        # still to 3.5 s, then 0.1 torso per frame: the frame at 3.8 s (drift 0.3) is the last inside the 0.35 box,
        # and N frames last N intervals, so the pause runs to the next frame time, 3.9 s
        self.assertAlmostEqual(p["duration_s"], 3.9)

    def test_a_leg_that_flags_does_not_end_it(self):
        e, tl, ts = clip(8, [("S1", 8)], [("S2", 8)], la=(("F1", 1), (U, 1), ("F1", 6)))
        m = build(e, tl, ts)
        (p,) = mv.pauses(m, tl, ts, [(500.0, 300.0)] * len(ts), 100.0)["pauses"]
        self.assertAlmostEqual(p["duration_s"], 8.0)

    def test_a_hand_that_flags_ends_it(self):
        e, tl, ts = clip(8, [("S1", 1.5), (U, 0.5), ("S1", 6)], [("S2", 8)])
        m = build(e, tl, ts)
        (p,) = mv.pauses(m, tl, ts, [(500.0, 300.0)] * len(ts), 100.0)["pauses"]
        self.assertAlmostEqual(p["start_s"], 2.0)
        self.assertAlmostEqual(p["duration_s"], 6.0)

    def test_foot_reset_is_not_a_hold_change(self):
        e, tl, ts = clip(8, [("S1", 8)], [("S2", 8)], la=(("F1", 2), (None, 1), ("F1", 5)))
        m = build(e, tl, ts)
        (p,) = mv.pauses(m, tl, ts, [(500.0, 300.0)] * len(ts), 100.0)["pauses"]
        self.assertAlmostEqual(p["duration_s"], 8.0)

    def test_only_after_climb_start(self):
        e, tl, ts = clip(10, [("S1", 10)], [("S2", 10)], ra=((None, 4), ("F2", 6)))
        m = build(e, tl, ts)
        (p,) = mv.pauses(m, tl, ts, [(500.0, 300.0)] * len(ts), 100.0)["pauses"]
        self.assertAlmostEqual(p["start_s"], 4.0)


class TestRouteSegments(unittest.TestCase):
    def test_segments_ignore_extra_matches_regrips_and_feet(self):
        lw = [("S1", 2), (None, 0.5), ("A", 2), (None, 0.2), ("A", 1.3), (None, 0.5), ("B", 6.5)]
        rw = [("S2", 3), (None, 0.5), ("A", 9.5)]                   # matches A at 3.5
        m = build(*clip(13, lw, rw, la=(("F1", 4), (None, 0.5), ("F3", 8.5))))
        res = mv.route_segments(m, [ID["S1"], ID["A"], ID["B"], ID["T"]])
        self.assertEqual(res["order"], [ID["S1"], ID["A"], ID["B"]])
        self.assertEqual(res["not_reached"], [ID["T"]])
        s0, s1 = res["segments"]
        self.assertEqual((s0["start_s"], s0["end_s"], s0["arriving_hand"]), (0.0, 2.5, "left_wrist"))
        self.assertAlmostEqual(s1["duration_s"], 6.5 - 2.5)
        self.assertEqual((s1["hand_moves"], s1["matches"], s1["regrips"], s1["foot_moves"]), (2, 1, 1, 1))


class TestBalanceOffset(unittest.TestCase):
    def test_offset_from_contact_midpoint_in_torso_lengths(self):
        e, tl, ts = clip(2, [("S1", 2)], [("S2", 2)], ra=((None, 1), ("F2", 1)))
        m = build(e, tl, ts)
        n = len(ts)
        pos = {"left_wrist": [(80.0, 400.0)] * n, "right_wrist": [(120.0, 400.0)] * n,
               "left_ankle": [(80.0, 600.0)] * n, "right_ankle": [(160.0, 600.0)] * n}
        off = mv.balance_offset(m, pos, ts, [(110.0, 500.0)] * n, 100.0)
        self.assertAlmostEqual(off[0], (110 - (80 + 120 + 80) / 3) / 100)      # right foot not on a hold yet
        self.assertAlmostEqual(off[15], (110 - (80 + 120 + 80 + 160) / 4) / 100)

    def test_fewer_than_two_contact_points_gives_none(self):
        e, tl, ts = clip(2, [("S1", 2)], [(None, 2)], la=((None, 2),), ra=((None, 2),))
        m = build(e, tl, ts)
        pos = {l: [(100.0, 100.0)] * len(ts) for l in hc.LIMBS}
        self.assertTrue(all(v is None for v in mv.balance_offset(m, pos, ts, [(0.0, 0.0)] * len(ts), 100.0)))


class TestSpeedPeaks(unittest.TestCase):
    SEG = [dict(index=0, start_s=0.0, end_s=2.0), dict(index=1, start_s=2.0, end_s=4.0)]

    def test_unset_settings_are_refused(self):
        with self.assertRaises(ValueError):
            mv.speed_peaks_per_segment([0.0], [0.0], self.SEG)
        with self.assertRaises(ValueError):
            mv.speed_peaks_per_segment([0.0], [0.0], self.SEG, smoothing_s=0.3)

    def test_peaks_found_per_segment_with_test_only_values(self):
        ts = [i / FPS for i in range(40)]
        sp = [0.0] * 40
        sp[10], sp[30] = 5.0, 1.0
        res = mv.speed_peaks_per_segment(ts, sp, self.SEG, smoothing_s=0.0, min_height=2.0)   # test-only values
        self.assertEqual(res[0]["peaks"], [dict(time_s=1.0, value=5.0)])
        self.assertEqual(res[1]["peaks"], [])                    # below the test-only height

    def test_none_breaks_a_run(self):
        ts = [i / FPS for i in range(20)]
        sp = [0.0, 1.0, None, 1.0, 0.0] + [0.0] * 15
        res = mv.speed_peaks_per_segment(ts, sp, self.SEG[:1], smoothing_s=0.0, min_height=0.5)
        self.assertEqual(res[0]["peaks"], [])                    # no local maximum inside either run


if __name__ == "__main__":
    unittest.main()
