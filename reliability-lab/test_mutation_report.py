from pathlib import Path
import unittest
from mutation_report import render


class MutationReportTests(unittest.TestCase):
    def test_actual_status_not_assumed(self):
        report = {"mutations": 2, "detected": 1, "results": [
            {"mutation": "a", "test": "test_a", "intent": "test", "status": "detected", "assertion": "expected != actual"},
            {"mutation": "b", "test": "test_b", "status": "survived"},
        ]}
        html = render(report)
        self.assertIn("1/2", html)
        self.assertIn("Some probes require attention", html)
        self.assertIn("PASS (survived)", html)
        self.assertIn("expected != actual", html)

    def test_escapes_untrusted_text(self):
        html = render({"mutations": 1, "detected": 0, "results": [
            {"mutation": "a", "test": "<script>", "status": "harness_error", "detail": "<img src=x onerror=alert(1)>"},
        ]})
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;img", html)
        self.assertIn("NOT ESTABLISHED", html)


if __name__ == "__main__":
    unittest.main()
