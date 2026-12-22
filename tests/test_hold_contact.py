"""Tests for hold_contact.py on synthetic data only (no footage, no model). Values passed to the placeholders are
test-only and labelled so."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hold_contact as hc  # noqa: E402
from occlusion_handling import Flag, FilledJoint  # noqa: E402
from metrics import JointSeries  # noqa: E402


def sq(cx, cy, s):
    return [(cx - s, cy - s), (cx + s, cy - s), (cx + s, cy + s), (cx - s, cy + s)]


def mk_layout(spec):
    """spec: list of (class_name, polygon). IDs follow build_layout's order; use class ids 0 hold, 1 descent, 2 volume."""
    ids = {"hold": 0, "descent_hold": 1, "volume": 2}
    merged = [(ids[c], p, (0, 0, 1, 1), 0.9, 0) for c, p in spec]
    return hc.build_layout(merged, {0: "hold", 1: "descent_hold", 2: "volume"}, {})


def fj(name, pos, flags, n=None):
    ts = [i * 0.1 for i in range(len(pos))]
    raw = JointSeries(name, list(pos), ts)
    return FilledJoint(name, raw, list(pos), list(flags), [None] * len(pos), [None] * len(pos))


def joints(per_limb, n):
    out = {}
    for limb in hc.LIMBS:
        pos, fl = per_limb.get(limb, ([None] * n, [Flag.UNAVAILABLE] * n))
        out[limb] = fj(limb, pos, fl)
    return out


O = Flag.OBSERVED


class TestLayout(unittest.TestCase):
    def test_deterministic_ids_sorted_y_then_x(self):
        a = mk_layout([("hold", sq(100, 200, 10)), ("hold", sq(50, 50, 10)), ("hold", sq(150, 50, 10))])
        self.assertEqual([h.centroid for h in a], [(50.0, 50.0), (150.0, 50.0), (100.0, 200.0)])
        self.assertEqual([h.hold_id for h in a], [0, 1, 2])

    def test_climber_filter_centroid_in_box_dropped(self):
        dets = [(0, sq(50, 50, 5), (0, 0, 1, 1), 0.9, 7), (0, sq(500, 500, 5), (0, 0, 1, 1), 0.9, 7),
                (0, sq(50, 50, 5), (0, 0, 1, 1), 0.9, 8)]
        kept, dropped = hc.filter_climber(dets, {7: (0.0, 0.0, 100.0, 100.0)})  # frame 8 has no box: kept
        self.assertEqual(dropped, 1)
        self.assertEqual([(d[4], round(hc.polygon_area_centroid(d[1])[1][0])) for d in kept], [(7, 500), (8, 50)])

    def test_reference_frame_selection(self):
        self.assertEqual(hc.first_person_free_frame([False, False, True, True]), 2)
        self.assertIsNone(hc.first_person_free_frame([False, False]))

    def test_lab_from_source_frame(self):
        img = np.zeros((100, 100, 3), np.uint8)
        img[:] = (0, 0, 255)  # red in BGR
        lay = hc.build_layout([(0, sq(50, 50, 30), (0, 0, 1, 1), 0.9, 3)], {0: "hold"}, {3: img})
        self.assertIsNotNone(lay[0].lab)
        self.assertGreater(lay[0].lab[1], 50)  # a* strongly positive for red
        self.assertIsNone(hc.build_layout([(0, sq(50, 50, 30), (0, 0, 1, 1), 0.9, 4)], {0: "hold"}, {3: img})[0].lab)


class TestContact(unittest.TestCase):
    def setUp(self):
        self.layout = mk_layout([("hold", sq(100, 100, 20)), ("volume", sq(100, 100, 60)), ("descent_hold", sq(300, 100, 20)),
                                 ("hold", sq(500, 100, 20))])
        self.by_c = {h.centroid[0]: h.hold_id for h in self.layout if h.class_name == "hold" or True}

    def hid(self, cls, cx):
        return [h.hold_id for h in self.layout if h.class_name == cls and round(h.centroid[0]) == cx][0]

    def test_inside_smallest_polygon_wins_over_volume(self):
        n = 3
        j = joints({"left_wrist": ([(100, 100)] * n, [O] * n)}, n)
        tl = hc.contact_timeline(self.layout, j, 0.0)  # 0.0 is a test-only margin
        self.assertEqual(tl["left_wrist"][0].hold_id, self.hid("hold", 100))

    def test_volume_contact_logged_when_only_on_volume(self):
        j = joints({"left_wrist": ([(150, 100)], [O])}, 1)
        tl = hc.contact_timeline(self.layout, j, 0.0)
        self.assertEqual(tl["left_wrist"][0].hold_id, self.hid("volume", 100))

    def test_descent_hold_ignored(self):
        j = joints({"left_wrist": ([(300, 100)], [O])}, 1)
        self.assertIsNone(hc.contact_timeline(self.layout, j, 0.0)["left_wrist"][0].hold_id)

    def test_margin_extends_contact(self):
        j = joints({"left_wrist": ([(530, 100)], [O])}, 1)  # 10 px outside the hold at x=500 (half-width 20)
        self.assertIsNone(hc.contact_timeline(self.layout, j, 0.0)["left_wrist"][0].hold_id)
        # median hold sqrt-area is 40; a test-only multiple of 0.5 gives a 20 px margin
        self.assertEqual(hc.contact_timeline(self.layout, j, 0.5)["left_wrist"][0].hold_id, self.hid("hold", 500))

    def test_tier3_and_unavailable_are_unknown_never_guessed(self):
        j = joints({"left_wrist": ([None, None], [Flag.TIER3, Flag.UNAVAILABLE])}, 2)
        tl = hc.contact_timeline(self.layout, j, 0.0)["left_wrist"]
        self.assertEqual([(f.hold_id, f.provenance, f.unknown_reason) for f in tl],
                         [(None, "unknown", "tier3"), (None, "unknown", "unavailable")])

    def test_filled_provenance_carried(self):
        j = joints({"left_wrist": ([(100, 100)], [Flag.TIER2])}, 1)
        self.assertEqual(hc.contact_timeline(self.layout, j, 0.0)["left_wrist"][0].provenance, "filled")

    def test_placeholder_none_refused(self):
        with self.assertRaises(ValueError):
            hc.contact_timeline(self.layout, joints({}, 1), None)

    def test_input_not_modified(self):
        pos = [(100.0, 100.0)] * 3
        j = joints({"left_wrist": (list(pos), [O] * 3)}, 3)
        before = list(j["left_wrist"].positions)
        hc.contact_timeline(self.layout, j, 0.0)
        self.assertEqual(j["left_wrist"].positions, before)


class TestEvents(unittest.TestCase):
    def setUp(self):
        self.layout = mk_layout([("hold", sq(100, 100, 20)), ("hold", sq(500, 100, 20))])
        self.ts = [i * 0.1 for i in range(12)]

    def tl(self, seq):
        return {"left_wrist": [hc.FrameContact(h, p, r) for h, p, r in seq]}

    def test_grouping_and_unknown_breaks(self):
        a = (0, "observed", None)
        u = (None, "unknown", "tier3")
        ev, st = hc.events_from_timeline(self.layout, self.tl([a, a, a, u, a, a, (1, "observed", None), (1, "filled", None)]),
                                         self.ts[:8], 0.0)  # 0.0 is a test-only minimum duration
        self.assertEqual([(e.hold_id, e.start_frame, e.end_frame, e.provenance) for e in ev],
                         [(0, 0, 2, "observed"), (0, 4, 5, "observed"), (1, 6, 7, "filled")])
        self.assertAlmostEqual(ev[0].duration_s, 0.3)
        self.assertAlmostEqual(st["unknown_share"]["left_wrist"], 1 / 8)

    def test_min_duration_drops_short_runs_boundary_kept(self):
        a = (0, "observed", None)
        n = (None, None, None)
        seq = [a, a, n, a, n, n]
        ev, st = hc.events_from_timeline(self.layout, self.tl([(h, p or "observed", r) for h, p, r in seq]), self.ts[:6], 0.2)
        self.assertEqual(len(ev), 1)           # the 2-frame run lasts 0.2 s: kept at exactly the minimum
        self.assertEqual(st["short_dropped"], 1)


def ev(hold_id, limb, start, cls="hold", dur=0.5):
    return hc.ContactEvent(hold_id, limb, cls, start, start + 3, start * 0.1, dur, "observed")


def empty_tl(n=40, unknown_at=()):
    out = {}
    for limb in hc.LIMBS:
        out[limb] = [hc.FrameContact(None, "unknown", "tier3") if i in unknown_at and limb in hc.HAND_LIMBS
                     else hc.FrameContact(None, "observed") for i in range(n)]
    return out


class TestStart(unittest.TestCase):
    def test_two_start_holds_within_window(self):
        r = hc.find_start_holds([ev(1, "left_wrist", 5), ev(2, "right_wrist", 8)], empty_tl(), 0.5)  # test-only window
        self.assertEqual((r["status"], r["start_holds"]), ("ok", [1, 2]))

    def test_one_hold_when_both_hands_share_it(self):
        r = hc.find_start_holds([ev(1, "left_wrist", 5), ev(1, "right_wrist", 6)], empty_tl(), 0.5)
        self.assertEqual(r["start_holds"], [1])

    def test_second_hand_outside_window_not_a_start(self):
        r = hc.find_start_holds([ev(1, "left_wrist", 5), ev(2, "right_wrist", 30)], empty_tl(), 0.5)
        self.assertEqual(r["start_holds"], [1])

    def test_feet_and_volumes_do_not_start_a_route(self):
        r = hc.find_start_holds([ev(0, "left_ankle", 1), ev(3, "left_wrist", 2, cls="volume"), ev(1, "right_wrist", 5)],
                                empty_tl(), 0.5)
        self.assertEqual(r["start_holds"], [1])

    def test_tier3_before_start_means_no_start(self):
        r = hc.find_start_holds([ev(1, "left_wrist", 5)], empty_tl(unknown_at=(2,)), 0.5)
        self.assertEqual((r["status"], r["start_holds"]), ("unknown_before_start", []))

    def test_unavailable_before_start_does_not_block(self):
        tl = empty_tl()
        tl["left_wrist"][2] = hc.FrameContact(None, "unknown", "unavailable")
        self.assertEqual(hc.find_start_holds([ev(1, "left_wrist", 5)], tl, 0.5)["start_holds"], [1])

    def test_no_hand_contact(self):
        self.assertEqual(hc.find_start_holds([ev(0, "left_ankle", 1)], empty_tl(), 0.5)["status"], "no_hand_contact_on_a_hold")


def route_layout(specs):
    """specs: (cx, cy, lab) with hold class; lab set explicitly."""
    lay = mk_layout([("hold", sq(cx, cy, 20)) for cx, cy, _ in specs])
    for h in lay:
        for cx, cy, lab in specs:
            if (round(h.centroid[0]), round(h.centroid[1])) == (cx, cy):
                h.lab = lab
    return lay


class TestRoute(unittest.TestCase):
    def test_colour_join_and_wraparound_pair(self):
        # two reds either side of the hue wrap have similar Lab; a blue is far
        red1, red2, blue = (50, 70, 40), (50, 68, 38), (30, 20, -60)
        lay = route_layout([(100, 500, red1), (200, 500, red2), (300, 500, blue)])
        ids = {round(h.centroid[0]): h.hold_id for h in lay}
        m = hc.colour_matched(lay, [ids[100]], 10.0)  # test-only cut-off
        self.assertEqual(sorted(m), sorted([ids[100], ids[200]]))

    def test_two_same_colour_clusters_only_start_cluster_kept(self):
        red = (50, 70, 40)
        lay = route_layout([(100, 500, red), (140, 500, red), (800, 500, red), (840, 500, red)])
        ids = {round(h.centroid[0]): h.hold_id for h in lay}
        # median sqrt-area is 40; test-only k = 3 gives a 120 px link radius
        events = [ev(ids[100], "left_wrist", 5), ev(ids[140], "left_wrist", 20)]
        r = hc.route_from_start_holds(lay, events, empty_tl(), 0.5, 5.0, 3.0)
        self.assertEqual(sorted(r["route_hold_ids"]), sorted([ids[100], ids[140]]))

    def test_finish_topmost_touched_and_unknown_does_not_advance(self):
        red = (50, 70, 40)
        lay = route_layout([(100, 500, red), (100, 300, red), (100, 100, red)])
        ids = {round(h.centroid[1]): h.hold_id for h in lay}
        events = [ev(ids[500], "left_wrist", 5), ev(ids[300], "right_wrist", 20)]  # the topmost hold (y=100) is not touched
        r = hc.route_from_start_holds(lay, events, empty_tl(), 0.5, 5.0, 8.0)
        self.assertEqual(sorted(r["route_hold_ids"]), sorted(ids.values()))
        self.assertEqual(r["finish_hold"], ids[300])
        self.assertEqual(r["progress_holds"], [ids[300], ids[500]])

    def test_no_start_gives_no_route_with_reason(self):
        lay = route_layout([(100, 500, (50, 70, 40))])
        r = hc.route_from_start_holds(lay, [], empty_tl(), 0.5, 5.0, 3.0)
        self.assertEqual((r["status"], r["route_hold_ids"]), ("no_hand_contact_on_a_hold", []))

    def test_placeholders_refused(self):
        lay = route_layout([(100, 500, (50, 70, 40))])
        with self.assertRaises(ValueError):
            hc.route_from_start_holds(lay, [], empty_tl(), 0.5, 5.0, None)

    def test_single_link_clusters(self):
        lab = hc.single_link_clusters([(0, 0), (10, 0), (100, 0)], 15.0)
        self.assertEqual(lab[0], lab[1])
        self.assertNotEqual(lab[1], lab[2])


if __name__ == "__main__":
    unittest.main()
