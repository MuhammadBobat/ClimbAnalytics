"""Labelling job 6 (D-095): the label scorer, on synthetic labels and synthetic app output only. Counts, not pass levels."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "validation"))
import score_own_labels as so  # noqa: E402

SQ = lambda x, y, r=20: [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]]  # noqa: E731
LAYOUT = {"status": "ok", "fingerprint": "fpA", "holds": [{"id": 0, "class": "hold", "polygon": SQ(100, 500), "centroid": [100, 500]},
                                                         {"id": 1, "class": "hold", "polygon": SQ(200, 400), "centroid": [200, 400]},
                                                         {"id": 2, "class": "hold", "polygon": SQ(300, 300), "centroid": [300, 300]}]}


def c(limb, hold, a, b, **kw):
    return {"limb": limb, "hold_id": hold, "hold_class": "hold", "start_s": a, "end_s": b, **kw}


def guess(events, **kw):
    g = {"schema": so.SCHEMA, "clip": "SYN.MOV", "fps": 10, "n_frames": 100, "layout": LAYOUT,
         "start": {"hold_based": {"status": "ok", "t_s": 1.2}, "pose_only_draft": {"status": "ok", "t_s": 3.0}},
         "end": {"hold_based": {"status": "not_reached", "t_s": None}, "pose_only_draft": {"status": "ok", "ends": {"A": 9.0, "B": None, "C": 8.5}}},
         "contacts": {"status": "ok", "events": events}, "moves": {"status": "ok", "hand_moves": 3},
         "pauses": {"hold_based": {"status": "not_available"}, "hips_still_spans": {"status": "ok", "spans": [{"start_s": 4.0, "end_s": 7.0}]}}}
    g.update(kw)
    return g


def label(contacts, **kw):
    return {"id": "L1", "fps": 10, "n_frames": 100, "layout": {"source": "labelling", "fingerprint": "fpA"}, "start_s": 1.0, "end_s": 9.5,
            "contacts": contacts, "pauses": [{"start_s": 4.5, "end_s": 6.0}, {"start_s": 8.0, "end_s": 9.0}], **kw}


class TIoU(unittest.TestCase):
    def test_values(self):
        self.assertEqual(so.tiou((0, 2), (1, 3)), 1 / 3)
        self.assertEqual(so.tiou((0, 1), (1, 2)), 0.0, "touching is not overlapping")
        self.assertEqual(so.tiou((0, 1), (0, 1)), 1.0)


class Matching(unittest.TestCase):
    def test_missed_extra_split_merged_and_tiou05(self):
        labs = [c("left_hand", 0, 0, 4), c("left_hand", 1, 5, 9), c("right_hand", 2, 0, 2), c("right_hand", 2, 3, 5), c("left_foot", 0, 0, 3)]
        app = [c("left_hand", 0, 0.2, 4.1),                       # one-to-one, tIoU >= 0.5
               c("left_hand", 1, 5, 6), c("left_hand", 1, 7, 9),  # split
               c("right_hand", 2, 1, 4),                          # merged (overlaps both right-hand labels)
               c("left_foot", 1, 0, 3),                           # wrong hold: the foot label is missed, this is extra
               c("right_foot", 0, 0, 1)]                          # extra
        r = so.score_clip(label(labs), guess(app))["contacts"]
        k = r["groups"]["all"]["counts"]
        self.assertEqual((k["n_labelled"], k["n_app"]), (5, 6))
        self.assertEqual((k["hit"], k["missed"], k["split"], k["split_app_pieces"]), (4, 1, 1, 2))
        self.assertEqual((k["correct"], k["extra"], k["merged"]), (4, 2, 1))
        self.assertEqual(k["one_to_one"], 1)
        self.assertEqual(k["tiou_0_5"], 2, "left 0 (0.93) and left 1 (0.5 with the 7-9 piece); the right-hand labels are 0.25 each")
        self.assertEqual(r["groups"]["feet"]["counts"]["missed"], 1)
        self.assertEqual(r["groups"]["hands"]["counts"]["missed"], 0)
        self.assertAlmostEqual(r["groups"]["all"]["rates"]["missed_of_labelled"], 1 / 5)
        self.assertEqual(r["label_tags"], ["hit", "split", "hit", "hit", "missed"])

    def test_hold_mapped_by_centroid_when_layouts_differ(self):
        lab = label([c("left_hand", 7, 0, 4, hold_centroid=[201, 399]), c("left_hand", 8, 5, 6, hold_centroid=[900, 900])],
                    layout={"source": "labelling", "fingerprint": "fpB"})
        r = so.score_clip(lab, guess([c("left_hand", 1, 0, 4)]))["contacts"]
        self.assertFalse(r["same_layout"])
        self.assertEqual(r["label_hold_not_in_app_layout"], 1)
        self.assertEqual(r["groups"]["all"]["counts"]["hit"], 1)
        self.assertEqual(r["label_tags"], ["hit", "missed"])

    def test_no_app_contacts_is_not_available_not_zero(self):
        g = guess([], contacts={"status": "not_available", "reason": "off", "events": []}, moves={"status": "not_available"})
        r = so.score_clip(label([c("left_hand", 0, 0, 4)]), g)
        self.assertEqual(r["contacts"]["status"], "not_available")
        self.assertEqual(r["moves"]["status"], "not_available")


class TimesMovesPauses(unittest.TestCase):
    def test_start_end_errors_are_signed_app_minus_label(self):
        t = so.score_clip(label([]), guess([]))["times"]
        self.assertEqual(t["start"]["app"]["hold_based"]["error_s"], 0.2)
        self.assertEqual(t["start"]["app"]["pose_only_draft"]["error_s"], 2.0)
        self.assertEqual(t["end"]["app"]["hold_based"]["status"], "not_reached")
        self.assertEqual(t["end"]["app"]["pose_only_draft_A"]["error_s"], -0.5)
        self.assertEqual(t["end"]["app"]["pose_only_draft_B"]["status"], "not_available")

    def test_move_count_difference_uses_the_move_builder_on_the_labels(self):
        hands = [c("left_hand", 0, 0, 3), c("left_hand", 1, 3.5, 6), c("left_hand", 2, 6.5, 10), c("right_hand", 0, 0, 10),
                 c("left_foot", 0, 0, 10), c("right_foot", 0, 0, 10)]
        m = so.score_clip(label(hands), guess([]))["moves"]
        self.assertEqual((m["label_hand_moves"], m["app_hand_moves"], m["difference"]), (2, 3, 1))

    def test_regrip_under_the_gap_limit_is_not_a_move(self):
        d = so.derive_from_contacts([c("left_hand", 0, 0, 3), c("left_hand", 0, 3.3, 6), c("right_hand", 0, 0, 10),
                                     c("left_foot", 0, 0, 10), c("right_foot", 0, 0, 10)], 10, 100)
        self.assertEqual(d["hand_moves"], 0)
        self.assertEqual(d["climb_start_s"], 0.0)

    def test_pauses_against_the_hips_still_spans(self):
        p = so.score_clip(label([]), guess([]))["pauses"]
        self.assertEqual(p["source"], "hips_still_spans")
        self.assertEqual((p["counts"]["hit"], p["counts"]["missed"], p["counts"]["extra"]), (1, 1, 0))


class AllClips(unittest.TestCase):
    def test_score_all_legacy_v0_self_and_cli(self):
        doc = {"clips": [{"clip": "SYN.MOV", "start_s": 1.1, "end_s": 9.0, "pauses": [{"n": 1, "real": False}]},
                         {"clip": "TWO.MOV", "labellings": [label([c("left_hand", 0, 0, 4)]), dict(label([c("left_hand", 0, 0.5, 4)]), id="L2")]},
                         {"clip": "NONE.MOV", "start_s": None, "end_s": None, "pauses": []}]}
        res = so.score_all(doc, {"SYN.MOV": guess([])})
        self.assertEqual([x["clip"] for x in res["clips"]], ["SYN.MOV"])
        r = res["clips"][0]
        self.assertEqual(r["labelling"], "v0")
        self.assertEqual(r["contacts"]["status"], "not_labelled")
        self.assertAlmostEqual(r["times"]["start"]["app"]["pose_only_draft"]["error_s"], 1.9)
        self.assertEqual(res["left_out"], {"TWO.MOV": "no app output file"})
        self.assertIn("no pass level", res["note"])
        s = so.score_all(doc, {}, self_check=True)
        self.assertEqual([x["clip"] for x in s["clips"]], ["TWO.MOV"])
        self.assertEqual(s["clips"][0]["contacts"]["groups"]["all"]["counts"]["one_to_one"], 1)
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "labels.json").write_text(json.dumps(doc))
            (Path(t) / "g").mkdir()
            (Path(t) / "g" / "SYN.json").write_text(json.dumps(guess([])))
            self.assertEqual(so.main(["--labels", f"{t}/labels.json", "--guesses", f"{t}/g", "--out", f"{t}/out.json"]), 0)
            self.assertEqual(json.loads((Path(t) / "out.json").read_text())["clips"][0]["clip"], "SYN.MOV")

    def test_no_threshold_or_pass_word_in_the_output(self):
        res = so.score_all({"clips": [{"clip": "SYN.MOV", "labellings": [label([c("left_hand", 0, 0, 4)])]}]}, {"SYN.MOV": guess([c("left_hand", 0, 0, 4)])})
        txt = json.dumps(res).lower()
        for w in ('"pass"', '"passed"', '"fail"', "threshold_"):
            self.assertNotIn(w, txt)


if __name__ == "__main__":
    unittest.main()
