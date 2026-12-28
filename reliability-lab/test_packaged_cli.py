"""Fast CLI regression checks; CI also installs the wheel in a clean environment."""
import json
import subprocess
import sys
import unittest

from agent_effects import Case, Step, __version__, run_contract
from effect_contract import Case as LegacyCase


class PackagedCliTests(unittest.TestCase):
    def test_legacy_import_identity(self):
        self.assertIs(LegacyCase, Case)
        self.assertTrue(callable(run_contract))
        self.assertEqual(__version__, "0.1.0")

    def _run(self, *args):
        return subprocess.run([sys.executable, "-m", "agent_effects", *args],
                              timeout=10, text=True, capture_output=True)

    def test_version(self):
        res = self._run("--version")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), __version__)

    def test_demo_passes(self):
        res = self._run("demo")
        self.assertEqual(res.returncode, 0, res.stderr)
        report = json.loads(res.stdout)
        self.assertEqual(report["steps_passed"], 2)

    def test_demo_detects_duplicate_effect(self):
        res = self._run("demo", "--negative-control")
        self.assertEqual(res.returncode, 1, res.stderr)
        checks = json.loads(res.stdout)["cases"][0]["steps"][-1]["checks"]
        self.assertEqual(checks, {"outcome": True, "same_receipt": True, "state": False})

    def test_cli_rejects_unknown_command(self):
        res = self._run("unknown")
        self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main()
