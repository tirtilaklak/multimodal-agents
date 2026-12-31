"""Synthetic boundary tests. Times are integer microseconds."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rebuild import profile


def row(t, standing=True, distance=6):
    return (t, standing, 99, distance)


def decision(samples, boundary=50_000):
    leg = [r for r in samples if r[0] < boundary]
    before, _ = profile(leg, 6, 3, boundary)
    full, across = profile(samples, 6, 3, boundary)
    return before, max(before, across), full


class Boundaries(unittest.TestCase):
    def test_exact_second(self):
        samples = [row(i*100_000) for i in range(11)]
        self.assertEqual(decision(samples), (0, 1_000_000, 1_000_000))
        self.assertEqual(decision(samples, 1_100_000), (1_000_000,)*3)

    def test_late_stop(self):
        self.assertEqual(decision([row(50_000), row(150_000)]), (-2, -2, 100_000))

    def test_gap(self):
        self.assertEqual(decision([row(0), row(100_001), row(150_000)]), (0, 0, 49_999))

    def test_later_return(self):
        for change in (row(40_000, False), row(40_000, True, 6.001)):
            self.assertEqual(decision([row(0), change, row(65_000), row(90_000)]), (0, 0, 25_000))

    def test_missing_and_passing(self):
        self.assertEqual(decision([]), (-2,)*3)
        self.assertEqual(decision([row(0, False)]), (-1,)*3)


if __name__ == "__main__":
    unittest.main()
