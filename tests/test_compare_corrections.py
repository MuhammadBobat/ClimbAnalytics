"""Synthetic tests for evaluation/0.5.5/compare_corrections.py (accepted / edited / deleted / added). No real photos."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "evaluation" / "0.5.5"))
import compare_corrections as cc  # noqa: E402

S = 256


def rect(x0, y0, x1, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)


class TestIoU(unittest.TestCase):
    def test_identical_and_disjoint(self):
        self.assertEqual(cc.iou(rect(10, 10, 49, 49), rect(10, 10, 49, 49)), 1.0)
        self.assertEqual(cc.iou(rect(10, 10, 49, 49), rect(100, 100, 120, 120)), 0.0)

    def test_half_overlap(self):
        # 40x40 and the same shifted by 20 columns: intersection 20x40, union 60x40
        self.assertAlmostEqual(cc.iou(rect(10, 10, 49, 49), rect(30, 10, 69, 49)), 800 / 2400)


    def test_large_masks_symmetric_and_repeatable(self):
        """Masks over 256 KiB, where NumPy 2.2.6 on Python 3.14 operator elision gave iou(a, b) = 1.0 for a small
        polygon inside a large one (PROTOCOL.md addendum B5)."""
        small = np.array([[1216.7, 842.6], [1275.7, 842.6], [1275.7, 889.9], [1216.7, 889.9]])
        big = np.array([[543.9, 462.7], [2276.7, 462.7], [2276.7, 2154.1], [543.9, 2154.1]])
        got = [cc.iou(small, big), cc.iou(big, small), cc.iou(small, big), cc.iou(big, small)]
        x0, y0 = 543, 462
        ma = cc._polygon_mask((1695, 1736), [(x - x0, y - y0) for x, y in small])
        mb = cc._polygon_mask((1695, 1736), [(x - x0, y - y0) for x, y in big])
        want = np.count_nonzero(np.logical_and(ma, mb)) / np.count_nonzero(np.logical_or(ma, mb))
        self.assertLess(want, 0.01)
        for g in got:
            self.assertAlmostEqual(g, want, places=9)


class TestComparePhoto(unittest.TestCase):
    def test_outcomes(self):
        props = [("volume", rect(10, 10, 109, 109)),   # accepted unchanged
                 ("hold", rect(150, 150, 189, 189)),    # edited: moved a little
                 ("hold", rect(200, 10, 220, 30)),      # deleted
                 ("hold", rect(10, 150, 49, 189))]      # class changed to volume
        corr = [("volume", rect(10, 10, 109, 109)),
                ("hold", rect(152, 150, 191, 189)),
                ("volume", rect(10, 150, 49, 189)),
                ("hold", rect(120, 10, 140, 30))]       # added
        pairs, counts = cc.compare_photo(props, corr)
        self.assertEqual(counts["volume"], dict(proposals=1, accepted=1, edited=1, deleted=0, added=0, final=2))
        self.assertEqual(counts["hold"], dict(proposals=3, accepted=0, edited=1, deleted=1, added=1, final=2))
        changed = [p for p in pairs if p["class_changed"]]
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]["outcome"], "edited")

    def test_below_same_object_iou_is_deleted_plus_added(self):
        pairs, counts = cc.compare_photo([("volume", rect(10, 10, 49, 49))], [("volume", rect(30, 10, 69, 49))])
        self.assertEqual(counts["volume"]["deleted"], 1)
        self.assertEqual(counts["volume"]["added"], 1)
        self.assertEqual(counts["volume"]["edited"], 0)

    def test_greedy_takes_best_pair_first(self):
        props = [("hold", rect(10, 10, 49, 49))]
        corr = [("hold", rect(12, 10, 51, 49)), ("hold", rect(10, 10, 49, 49))]
        pairs, counts = cc.compare_photo(props, corr)
        self.assertEqual([p for p in pairs if p["outcome"] == "accepted"][0]["corrected"], 2)
        self.assertEqual(counts["hold"]["added"], 1)


class TestMain(unittest.TestCase):
    def test_end_to_end(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "props").mkdir()
        (tmp / "props" / "volumes__IMG_1.txt").write_text(
            "0 " + " ".join(f"{float(x) / S!r} {float(y) / S!r}" for x, y in rect(10, 10, 109, 109)) + "\n")
        exp = tmp / "export"
        (exp / "train" / "images").mkdir(parents=True)
        (exp / "train" / "labels").mkdir(parents=True)
        (exp / "data.yaml").write_text("names: [hold, volume]\n")  # different order from the proposals: read from yaml
        cv2.imwrite(str(exp / "train" / "images" / "volumes__IMG_1_jpg.rf.ab12.jpg"), np.zeros((S, S, 3), np.uint8))
        (exp / "train" / "labels" / "volumes__IMG_1_jpg.rf.ab12.txt").write_text(
            "1 " + " ".join(f"{float(x) / S!r} {float(y) / S!r}" for x, y in rect(10, 10, 109, 109)) + "\n")
        with open(tmp / "index.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["photo_id", "width", "height", "set"])
            w.writeheader()
            w.writerow(dict(photo_id="volumes__IMG_1", width=S, height=S, set="rule_setting"))
        code = cc.main([str(exp), "--proposals", str(tmp / "props"), "--index", str(tmp / "index.csv"),
                        "--out", str(tmp / "out")])
        self.assertEqual(code, 0)
        rows = {r["cls"]: r for r in csv.DictReader(open(tmp / "out" / "corrections_per_photo.csv"))}
        self.assertEqual(rows["volume"]["accepted"], "1")


if __name__ == "__main__":
    unittest.main()
