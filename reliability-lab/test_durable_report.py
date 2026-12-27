import json
import unittest
from pathlib import Path
from durable_report import render

class DurableReportTests(unittest.TestCase):
    def test_report_is_reproducible_and_labels_recorded_evidence(self):
        path = Path(__file__).parent
        report = render(json.loads((path / "durable-recovery.json").read_text()))
        self.assertEqual(report, (path / "durable-recovery.html").read_text())
        self.assertIn("recorded evidence, not a live execution", report)
        self.assertIn('id="before_commit"', report)
        self.assertIn('id="after_commit"', report)

    def test_escapes_raw_evidence(self):
        data = json.loads((Path(__file__).parent / "durable-recovery.json").read_text())
        data["cases"]["before_commit"]["note"] = "<script>bad</script>"
        report = render(data)
        self.assertNotIn("<script>bad</script>", report)
        self.assertIn("&lt;script&gt;bad&lt;/script&gt;", report)
