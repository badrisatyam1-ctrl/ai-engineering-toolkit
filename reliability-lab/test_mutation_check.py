"""Test the mutation runner's evidence boundary without altering live code."""
import unittest
from pathlib import Path
from mutation_check import Mutation, classify, mutate


class MutationHarnessTests(unittest.TestCase):
    def test_isolated_baseline_can_import_shared_package(self):
        from mutation_check import run_test
        source = (Path(__file__).parent / "agentlab.py").read_text()
        status, output = run_test(source, "test_duplicate_call_uses_cache")
        self.assertEqual(status, "passed", output)

    def test_exact_anchor(self):
        change = Mutation("x", "x = 1", "x = 2", "test_x", "example")
        self.assertEqual(mutate("x = 1", change), "x = 2")

    def test_missing_anchor(self):
        with self.assertRaises(ValueError):
            mutate("x = 3", Mutation("x", "x = 1", "x = 2", "test_x", "example"))

    def test_ambiguous_anchor(self):
        with self.assertRaises(ValueError):
            mutate("x = 1\nx = 1", Mutation("x", "x = 1", "x = 2", "test_x", "example"))

    def test_invalid_source_is_not_detection(self):
        with self.assertRaises(SyntaxError):
            mutate("x = 1", Mutation("x", "x = 1", "x =", "test_x", "example"))

    def test_only_selected_assertion_failure_counts(self):
        self.assertEqual(classify(1, "FAIL: test_x (mod.Case.test_x)\nRan 1 test in 0.01s\nFAILED (failures=1)\n", "test_x"), "assertion_failed")
        self.assertEqual(classify(1, "ERROR: test_x (mod.Case.test_x)\nRan 1 test in 0.01s\nFAILED (errors=1)\n", "test_x"), "harness_error")

    def test_surviving_mutant(self):
        self.assertEqual(classify(0, "Ran 1 test in 0.01s\n\nOK\n", "test_x"), "passed")


if __name__ == "__main__":
    unittest.main()
