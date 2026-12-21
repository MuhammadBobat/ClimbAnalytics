"""
Minimal failing example for the NumPy 2.2.6 / Python 3.14 fault found in step 0.5.5 (PROTOCOL.md addendum B5,
DECISIONS.md environment entry, DISSERTATION_NOTES.md gaps row 79). No data, no repo code: plain NumPy only.

NumPy avoids a temporary in `x + y` by reusing `x`'s memory when `x` looks like a temporary (reference count 1) and
is at least 256 KiB. CPython 3.14 stopped counting the reference a local variable lends to the operand stack
(LOAD_FAST_BORROW), so a local variable that is still in use can look like a temporary. NumPy added a 3.14
workaround to `main` in PR numpy/numpy#28748 (merged 2025-04-22, closes numpy/numpy#28681); the 2.2.x line, which
includes 2.2.6, does not have it.

These tests PASS when NumPy is correct and FAIL in the old environment (NumPy 2.2.6, Python 3.14.7). A failure here
means: do not trust any result computed in that environment. The arrays own their data, and nothing here uses an
in-place operator, a view or an out= argument, so the fault is not in our own code.
"""
import unittest

import numpy as np

BIG = 600_000  # float64: 4.8 MB, well over NumPy's 256 KiB elision threshold; bool masks below use 1 byte each


def float_operands_survive():
    x = np.zeros(BIG)
    y = np.ones(BIG)
    z = x + y  # x must stay all zeros
    return x, z


def bool_operands_survive():
    a = np.zeros((1000, 1000), bool)
    a[:5, :5] = True
    b = np.ones((1000, 1000), bool)
    r = a | b  # a must keep its 25 True pixels
    return a, r


def bool_and_is_not_order_dependent():
    small = np.zeros((1000, 1000), bool)
    small[100:150, 100:150] = True
    big = np.zeros((1000, 1000), bool)
    big[:900, :900] = True
    first = np.count_nonzero(small & big)
    union = np.count_nonzero(small | big)
    second = np.count_nonzero(small & big)
    return first, union, second


class TestTemporaryElision(unittest.TestCase):
    def test_float_add_leaves_left_operand_unchanged(self):
        x, z = float_operands_survive()
        self.assertEqual(float(x.sum()), 0.0, "x was overwritten by x + y")
        self.assertEqual(float(z.sum()), float(BIG))

    def test_bool_or_leaves_left_operand_unchanged(self):
        a, r = bool_operands_survive()
        self.assertEqual(int(np.count_nonzero(a)), 25, "a was overwritten by a | b")
        self.assertEqual(int(np.count_nonzero(r)), 1_000_000)

    def test_bool_and_or_give_stable_counts(self):
        first, union, second = bool_and_is_not_order_dependent()
        self.assertEqual(first, 2500)
        self.assertEqual(union, 900 * 900)
        self.assertEqual(second, 2500)


if __name__ == "__main__":
    unittest.main()
