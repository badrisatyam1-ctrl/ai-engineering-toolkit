import unittest
from fractions import Fraction
from pilot import BASELINE, REFERENCE, FAULTS, evaluate, matches, mean_c, equivalent_mean

class Verification(unittest.TestCase):
    def test_reference_expected_values_independently(self):
        # Exact rational arithmetic, separate from implementation's float mean.
        for name, rows, expected in BASELINE + REFERENCE:
            vals = [Fraction(v) if u == "C" else (Fraction(v)-32)*5/9
                    for v, u in rows if v is not None]
            oracle = sum(vals)/len(vals) if vals else None
            with self.subTest(case=name):
                self.assertTrue(matches(float(oracle) if oracle is not None else None, expected))
    def test_valid_controls(self):
        for candidate in (mean_c, equivalent_mean):
            for name, rows, expected in BASELINE + REFERENCE:
                with self.subTest(case=name, candidate=candidate.__name__):
                    self.assertTrue(matches(candidate(rows), expected))
    def test_all_faults_observable(self):
        for fault in FAULTS:
            with self.subTest(fault=fault):
                self.assertTrue(any(not matches(mean_c(rows, fault), expected)
                                    for _, rows, expected in BASELINE + REFERENCE))
    def test_order_invariance(self):
        for _, rows, expected in BASELINE + REFERENCE:
            self.assertTrue(matches(mean_c(list(reversed(rows))), expected))
    def test_counts(self):
        report = evaluate()
        self.assertEqual(len(report["detail"]), 10)
        for condition in report["summary"].values():
            self.assertEqual(condition["total_faults"], 8)
            self.assertEqual(condition["valid_controls"], 2)
            self.assertEqual(condition["false_positives"], 0)

if __name__ == "__main__":
    unittest.main()
