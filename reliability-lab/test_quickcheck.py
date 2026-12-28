"""Exercise the public quickcheck CLI, including its nonzero failure semantics."""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from agentlab import SCENARIOS
from quickcheck import main

HERE = Path(__file__).resolve().parent


def cli(*args):
    return subprocess.run([sys.executable, str(HERE / "quickcheck.py"), *args],
                          capture_output=True, text=True, timeout=10, check=False)


class QuickcheckTests(unittest.TestCase):
    def test_default_lost_ack(self):
        result = cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS lost_ack", result.stdout)
        self.assertIn("Handler attempts: expected=2; observed=2", result.stdout)
        self.assertIn("Committed effects: expected=1; observed=1", result.stdout)

    def test_list(self):
        result = cli("--list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), list(SCENARIOS))

    def test_selected_cases_json_and_no_duplicate_runs(self):
        result = cli("--scenario", "lost_ack", "--scenario", "duplicate",
                     "--scenario", "lost_ack", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual([c["scenario"] for c in payload["cases"]],
                         ["lost_ack", "duplicate"])
        self.assertEqual([c["record"]["effects"] for c in payload["cases"]], [1, 1])

    def test_all_produces_complete_report(self):
        result = cli("--all", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(len(payload["cases"]), len(SCENARIOS))
        self.assertTrue(all(c["passed"] for c in payload["cases"]))

    def test_unknown_scenario_is_rejected(self):
        result = cli("--scenario", "not_a_case")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def test_invariant_failure_exits_nonzero(self):
        failed = {"passed": False, "record": {},
                  "checks": [{"label": "Committed effects", "passed": False,
                              "expected": 1, "observed": 2}]}
        with patch("quickcheck.capture", new=AsyncMock(return_value=failed)):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                status = main([])
        self.assertEqual(status, 1)
        self.assertIn("FAIL lost_ack", output.getvalue())
        self.assertIn("expected=1; observed=2", output.getvalue())


if __name__ == "__main__":
    unittest.main()
