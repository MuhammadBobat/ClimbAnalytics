"""Tests for evaluation/0.5.5/apply_author_review.py (PROTOCOL.md addendum C), on synthetic text only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation" / "0.5.5"))
import apply_author_review as ar  # noqa: E402

TEXT = """# header
---

Central Red
Image 2: Perfect.
Image 7: Good, but misses part of the hold.
Image 9: Only captures a small section (approximately half) of the hold.
Image 10: Excluded.

Central Green
- All usable images: Perfect.

Central Yellow
Image 2: Near perfect.
All remaining images: Excluded.

Sheet Black.jpg
- not a colour section
"""


class TestParse(unittest.TestCase):
    def test_items_and_blankets(self):
        items, blanket = ar.parse_review(TEXT)
        self.assertEqual(items[("red", 2)], "Perfect.")
        self.assertEqual(items[("red", 10)], "Excluded.")
        self.assertEqual(set(items), {("red", 2), ("red", 7), ("red", 9), ("red", 10), ("yellow", 2)})
        self.assertTrue(blanket["green"].startswith("All usable images"))
        self.assertTrue(blanket["yellow"].startswith("All remaining images"))


class TestDecide(unittest.TestCase):
    def test_wrong_is_excluded(self):
        self.assertEqual(ar.decide("usable", 0, "", "Excluded.", None)[0], "excluded")

    def test_perfect_keeps_and_does_not_clear_flag(self):
        st, fl, _, _ = ar.decide("usable", 1, "", "Perfect.", None)
        self.assertEqual((st, fl), ("usable", 1))

    def test_half_is_usable_and_flagged(self):
        for remark in ("Only captures approximately half of the hold.", "Captures a small section of the hold."):
            st, fl, _, _ = ar.decide("usable", 0, "", remark, None)
            self.assertEqual((st, fl), ("usable", 1), remark)

    def test_tiny_miss_is_not_partial(self):
        self.assertEqual(ar.decide("usable", 0, "", "Misses a tiny section of the hold.", None)[:2], ("usable", 0))
        self.assertEqual(ar.decide("usable", 0, "", "Usable, but misses some of the hold.", None)[:2], ("usable", 0))

    def test_unmentioned_keeps_assistant_mark(self):
        self.assertEqual(ar.decide("usable", 1, "", None, None)[:2], ("usable", 1))
        self.assertEqual(ar.decide("excluded", 0, "no mask", None, None)[0], "excluded")

    def test_conflict_stays_excluded(self):
        st, _, reason, whose = ar.decide("excluded", 0, "no mask", "Good, but misses part of the hold.", None)
        self.assertEqual(st, "excluded")
        self.assertIn("CONFLICT", reason)

    def test_blanket_exclusion_never_applies_silently_to_a_usable_photo(self):
        with self.assertRaises(SystemExit):
            ar.decide("usable", 0, "", None, "All remaining images: Excluded.")

    def test_green_blanket_keeps_usable(self):
        st, fl, _, _ = ar.decide("usable", 0, "", None, "All usable images: Perfect.")
        self.assertEqual((st, fl), ("usable", 0))


if __name__ == "__main__":
    unittest.main()
