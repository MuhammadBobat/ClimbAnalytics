"""Synthetic tests for evaluation/0.5.5/volume_mask_check.py (step 0.5.5 stage 2). No real photos are used.

Polygons use a 256 x 256 frame so normalised coordinates are exact binary fractions (k/256) and the runtime
rasteriser's int32 truncation cannot shift an edge by one pixel. A rectangle with corners at a and b (inclusive)
covers (b - a + 1) pixels per side with cv2.fillPoly.
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "evaluation" / "0.5.5"))
import volume_mask_check as vm  # noqa: E402
from hold_detection import compute_mask_pixel_counts  # noqa: E402

S = 256


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class TestAnalysePhoto(unittest.TestCase):
    def test_volume_alone_matches_runtime_erosion(self):
        p = rect(10, 10, 109, 109)  # 100 x 100
        row = vm.analyse_photo((S, S), [(1, "volume", p)], erode_px=5)[0]
        full, eroded, _, _, _ = compute_mask_pixel_counts((S, S), p, 5)
        self.assertEqual(row["full_mask_px"], 10000)
        self.assertEqual(row["full_mask_px"], full)
        self.assertEqual(row["eroded_px"], eroded)
        self.assertEqual(row["eroded_px"], 90 * 90)
        self.assertEqual(row["removed_px"], 0)

    def test_mounted_hold_removed_then_eroded_around_it(self):
        vol = rect(10, 10, 109, 109)           # 100 x 100
        hold = rect(50, 50, 69, 69)            # 20 x 20, fully inside
        row = vm.analyse_photo((S, S), [(1, "volume", vol), (2, "hold", hold)], erode_px=5)[0]
        self.assertEqual(row["surface_px"], 10000 - 400)
        self.assertEqual(row["removed_px"], 400)
        # outer edge shrinks by 5 (90 x 90); the hole grows by 5 on each side (30 x 30)
        self.assertEqual(row["eroded_px"], 90 * 90 - 30 * 30)
        self.assertEqual(row["n_overlapping_holds"], 1)
        self.assertEqual(row["overlapping_hold_lines"], "2")

    def test_hold_partly_outside_only_overlap_removed(self):
        vol = rect(10, 10, 109, 109)
        hold = rect(100, 40, 119, 59)          # 20 x 20, 10 columns inside the volume
        row = vm.analyse_photo((S, S), [(1, "volume", vol), (2, "hold", hold)], erode_px=0)[0]
        self.assertEqual(row["removed_px"], 10 * 20)

    def test_smallest_polygon_wins_between_two_volumes(self):
        big = rect(10, 10, 109, 109)           # 10000
        small = rect(90, 90, 129, 129)         # 40 x 40 = 1600, overlaps big by 20 x 20
        rows = {r["volume_line"]: r for r in vm.analyse_photo((S, S), [(1, "volume", big), (2, "volume", small)], 0)}
        self.assertEqual(rows[1]["surface_px"], 10000 - 400)
        self.assertEqual(rows[2]["surface_px"], 1600)

    def test_hold_larger_than_volume_takes_nothing_from_hold(self):
        # the rule is "smallest wins", whatever the class: a volume smaller than an overlapping hold keeps its pixels
        vol = rect(10, 10, 29, 29)             # 400
        hold = rect(0, 0, 99, 99)              # 10000
        row = vm.analyse_photo((S, S), [(1, "volume", vol), (2, "hold", hold)], 0)[0]
        self.assertEqual(row["surface_px"], 400)

    def test_small_volume_emptied_by_erosion_is_reported(self):
        row = vm.analyse_photo((S, S), [(1, "volume", rect(10, 10, 17, 17))], erode_px=5)[0]  # 8 x 8
        self.assertEqual(row["eroded_px"], 0)
        self.assertEqual(row["emptied"], 1)

    def test_holds_not_reported_as_rows(self):
        self.assertEqual(vm.analyse_photo((S, S), [(1, "hold", rect(10, 10, 50, 50))]), [])


class TestPhotoId(unittest.TestCase):
    def test_roboflow_suffix_removed(self):
        self.assertEqual(vm.photo_id_of("volumes__IMG_3663_jpg.rf.0a1b2c3d4e"), "volumes__IMG_3663")
        self.assertEqual(vm.photo_id_of("volumes__IMG_3663"), "volumes__IMG_3663")
        self.assertEqual(vm.photo_id_of("IMG_3663_HEIC.rf.b77b53eaf0dea02aee07f08a44d9a5ce"), "volumes__IMG_3663")

    def test_protocol_names(self):
        self.assertEqual(vm.protocol_names(["Hold", "Volumes"]), ["hold", "volume"])
        self.assertEqual(vm.protocol_names(["volume", "hold"]), ["volume", "hold"])
        self.assertIsNone(vm.protocol_names(["Hold", "Volume"]))
        self.assertIsNone(vm.protocol_names(["hold", "Hold"]))


def write_export(root: Path, names, labels: dict[str, list[str]], size=(S, S)):
    (root / "train" / "images").mkdir(parents=True)
    (root / "train" / "labels").mkdir(parents=True)
    (root / "data.yaml").write_text("names: [" + ", ".join(names) + "]\n")
    for stem, lines in labels.items():
        cv2.imwrite(str(root / "train" / "images" / f"{stem}.jpg"), np.zeros((size[1], size[0], 3), np.uint8))
        (root / "train" / "labels" / f"{stem}.txt").write_text("\n".join(lines) + "\n")


def norm(poly):
    # exact (repr) values: with rounded decimals, k/256 can come back as k - 1e-7 and the runtime rasteriser's
    # int32 truncation (hold_detection._polygon_mask) drops the edge pixel; see test_rounded_coordinates_lose_an_edge
    return " ".join(f"{x / S!r} {y / S!r}" for x, y in poly)


def write_index(path: Path, ids):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["photo_id", "width", "height", "set"])
        w.writeheader()
        for i in ids:
            w.writerow(dict(photo_id=i, width=S, height=S, set="rule_setting"))


class TestRasteriserTruncation(unittest.TestCase):
    def test_rounded_coordinates_lose_an_edge(self):
        """Records existing runtime behaviour (not changed here): 109/256 written to 7 decimals reads back just
        below 109, int32 truncation gives 108, so a 100 x 100 rectangle rasterises as 99 x 99."""
        p = [(float(f"{x / S:.7f}") * S, float(f"{y / S:.7f}") * S) for x, y in rect(10, 10, 109, 109)]
        row = vm.analyse_photo((S, S), [(1, "volume", p)], erode_px=0)[0]
        self.assertEqual(row["full_mask_px"], 99 * 99)


class TestMainEndToEnd(unittest.TestCase):
    def run_main(self, names, labels, ids):
        tmp = Path(tempfile.mkdtemp())
        write_export(tmp / "export", names, labels)
        write_index(tmp / "index.csv", ids)
        code = vm.main([str(tmp / "export"), "--index", str(tmp / "index.csv"), "--out", str(tmp / "out")])
        return code, tmp / "out"

    def test_end_to_end_counts_and_files(self):
        labels = {"volumes__IMG_1_jpg.rf.abc": [f"0 {norm(rect(10, 10, 109, 109))}", f"1 {norm(rect(50, 50, 69, 69))}"]}
        code, out = self.run_main(["volume", "hold"], labels, ["volumes__IMG_1", "volumes__IMG_2"])
        self.assertEqual(code, 0)
        rows = list(csv.DictReader(open(out / "volume_masks.csv")))
        self.assertEqual(len(rows), 1)
        self.assertEqual(int(rows[0]["eroded_px"]), 90 * 90 - 30 * 30)
        self.assertIn("missing from export: volumes__IMG_2", (out / "volume_masks.md").read_text())

    def test_class_order_read_from_yaml(self):
        labels = {"volumes__IMG_1": [f"1 {norm(rect(10, 10, 109, 109))}", f"0 {norm(rect(50, 50, 69, 69))}"]}
        code, out = self.run_main(["hold", "volume"], labels, ["volumes__IMG_1"])
        self.assertEqual(code, 0)
        rows = list(csv.DictReader(open(out / "volume_masks.csv")))
        self.assertEqual(int(rows[0]["removed_px"]), 400)

    def test_wrong_class_names_refused(self):
        code, _ = self.run_main(["Volumes", "Holds"], {"volumes__IMG_1": [f"0 {norm(rect(1, 1, 9, 9))}"]},
                                ["volumes__IMG_1"])
        self.assertEqual(code, 2)

    def test_box_format_line_refused(self):
        code, out = self.run_main(["volume", "hold"], {"volumes__IMG_1": ["0 0.5 0.5 0.2 0.2"]}, ["volumes__IMG_1"])
        self.assertEqual(code, 2)
        self.assertFalse((out / "volume_masks.csv").exists())

    def test_unknown_photo_refused(self):
        code, _ = self.run_main(["volume", "hold"], {"other__IMG_9": [f"0 {norm(rect(1, 1, 9, 9))}"]},
                                ["volumes__IMG_1"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
