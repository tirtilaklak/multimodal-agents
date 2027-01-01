"""Exercise the inventory and independently verify two synthetic feasible tables."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import json
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import panel


class TestPanel(unittest.TestCase):
    def test_some_assignments_have_undefined_pairs(self):
        # Two tied tasks and 63 unanimous approvals. Enumerate all 36
        # ordered assignments without the symmetry reduction in panel.py.
        from itertools import combinations
        values = set()
        for a, b in product(combinations(range(4), 2), repeat=2):
            votes = [[int(i in a), int(i in b)] + [1]*63 for i in range(4)]
            kappas = []
            for x, y in combinations(votes, 2):
                observed = Q(sum(u == v for u,v in zip(x,y)), 65)
                chance = Q(sum(x)*sum(y)+(65-sum(x))*(65-sum(y)), 65**2)
                if chance == 1:
                    break
                kappas.append((observed-chance)/(1-chance))
            if len(kappas) == 6:
                values.add(sum(kappas)/6)
        self.assertEqual(values, {Q(15937,73344), Q(31,96)})
        self.assertEqual(panel.allowed_pair_means((0,0,2,0,63)), (False,True))

    def test_half_points(self):
        self.assertEqual(panel.possible_totals(), [116])
        self.assertFalse(panel.compatible(Q(11500, 130), "89.2"))
        self.assertFalse(panel.compatible(Q(11700, 130), "89.2"))

    def test_boundaries(self):
        self.assertTrue(panel.compatible(Q(205, 1000), "0.21"))
        self.assertFalse(panel.compatible(Q(215, 1000), "0.21"))

    def test_histograms(self):
        self.assertEqual(len(set(panel.histograms(116))), 2040)
        for h in panel.histograms(116):
            self.assertEqual(sum(h), 65)
            self.assertEqual(h[2]+2*(h[3]+h[4]), 116)
            self.assertGreaterEqual(min(h), 0)

    def test_sorted_splits(self):
        for n in range(8):
            all_parts = set(product(range(n+1), repeat=4))
            good = {a for a in all_parts if sum(a) == n}
            self.assertEqual(set(panel.split(n, 4)), good)
            self.assertEqual(set(panel.split(n, 4, True)), {tuple(sorted(a)) for a in good})

    def test_synthetic_witnesses(self):
        # These are invented 16-cell frequency tables. No source labels enter.
        # Bits are yes votes in abstract slots, with 1=yes and 0=no.
        for bins, target in [
            ({"1111":48, "0001":3, "0011":8, "0111":1, "1011":1, "1101":2,
              "1110":2}, (0,3,8,6,48)),
            ({"1111":51, "0100":1, "1010":2, "1100":10, "1110":1}, (0,1,12,1,51)),
        ]:
            hist = Counter()
            for cell, count in bins.items():
                hist[cell.count("1")] += count
            self.assertEqual(tuple(hist[k] for k in range(5)), target)
            pair_kappas = []
            observed = []
            for i, j in panel.PAIRS:
                p = Q(sum(n for cell,n in bins.items() if cell[i] == cell[j]),65)
                expected = sum(
                    Q(sum(n for cell,n in bins.items() if cell[i] == bit),65)
                    * Q(sum(n for cell,n in bins.items() if cell[j] == bit),65)
                    for bit in "01")
                observed.append(p)
                pair_kappas.append((p-expected)/(1-expected))
            self.assertTrue(panel.compatible(sum(pair_kappas)/6, "0.21"))
            pooled = sum(Q(sum(n*cell.count(bit) for cell,n in bins.items()),260)**2
                         for bit in "01")
            f = (sum(observed)/6-pooled)/(1-pooled)
            self.assertEqual(f, panel.fleiss(target))
            self.assertTrue(panel.compatible(f, "0.28"))
            self.assertEqual(panel.measures(target)["pedestrian_credit_min_max"], [8,15])

    def test_exhaustive(self):
        result = json.loads(json.dumps(panel.compute()))
        self.assertEqual(result, json.loads((HERE / "expected.json").read_text()))
        self.assertEqual(result["histograms_also_matching_fleiss"], 26)
        self.assertEqual(result["histograms_in_wider_cohen_band_0_20_through_0_22"],
                         [[0,3,8,6,48],[0,1,12,1,51]])


if __name__ == "__main__":
    unittest.main()
