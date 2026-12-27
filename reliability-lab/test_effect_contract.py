"""Exercise the generic contract, actual SQLite reference and negative controls."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path

from contract_example import CASES, sqlite_factory
from effect_contract import Case, Step, run_contract


def single(**kwargs):
    values = dict(name="one", scope="scope", operation="operation", payload={"qty": 2},
                  expected_state={"effects": 1}, expected_receipt={"ok": True})
    values.update(kwargs)
    return Case("case", (Step(**values),))


def factory_for(adapter):
    @contextmanager
    def factory():
        yield adapter
    return factory


class BasicAdapter:
    def invoke(self, scope, operation, payload):
        return {"ok": True}

    def observe(self):
        return {"effects": 1}


class EffectContractTests(unittest.TestCase):
    def test_actual_sqlite_reference(self):
        result = run_contract(sqlite_factory(), CASES)
        self.assertTrue(result["passed"])
        self.assertEqual((result["cases_passed"], result["cases_total"]), (4, 4))
        self.assertEqual((result["steps_passed"], result["steps_total"]), (11, 11))

    def test_same_receipt_does_not_prove_same_effect(self):
        result = run_contract(sqlite_factory(True), CASES)
        self.assertFalse(result["passed"])
        replay = result["cases"][0]["steps"][-1]
        self.assertEqual(replay["checks"],
                         {"outcome": True, "state": False, "same_receipt": True})
        self.assertFalse(replay["passed"])
        terminal = result["cases"][-1]["steps"][-1]
        self.assertTrue(terminal["checks"]["same_receipt"])
        self.assertFalse(terminal["checks"]["state"])

    def test_bad_contract_is_rejected_before_adapter_opens(self):
        opened = []
        def forbidden():
            opened.append(True)
            raise AssertionError("must not open")
        invalid = (
            [],
            [single(same_receipt_as="later")],
            [single(outcome="conflict")],  # still requires a receipt
            [single(payload={"qty": float("nan")})],
            [single(), single()],
        )
        for cases in invalid:
            with self.subTest(cases=len(cases)), self.assertRaises(ValueError):
                run_contract(forbidden, cases)
        self.assertEqual(opened, [])

    def test_unexpected_exception_redacted_observer_still_runs(self):
        class Adapter(BasicAdapter):
            observed = False
            def invoke(self, scope, operation, payload):
                raise RuntimeError("private-exception-value")
            def observe(self):
                self.observed = True
                return {"effects": 1, "secret": "private-state-value"}
        adapter = Adapter()
        report = run_contract(factory_for(adapter),
                              [single(payload={"secret": "private-payload-value"})])
        self.assertTrue(adapter.observed)
        self.assertFalse(report["passed"])
        self.assertEqual(report["cases"][0]["steps"][0]["observed_outcome"], "unexpected_error")
        for private in ("private-exception-value", "private-state-value", "private-payload-value"):
            self.assertNotIn(private, json.dumps(report))

    def test_invalid_receipt_or_observer_failure_cannot_pass(self):
        class Adapter(BasicAdapter):
            def invoke(self, scope, operation, payload):
                return {"invalid": float("nan")}
            def observe(self):
                raise RuntimeError("state unavailable")
        report = run_contract(factory_for(Adapter()), [single()])
        self.assertFalse(report["passed"])
        step = report["cases"][0]["steps"][0]
        self.assertEqual(step["observed_outcome"], "invalid_receipt")
        self.assertFalse(step["checks"]["state"])
        self.assertFalse(step["checks"]["outcome"])

    def test_input_and_expected_state_are_snapshotted(self):
        payload = {"qty": 2}
        expected = {"effects": 1}
        class Adapter(BasicAdapter):
            def invoke(self, scope, operation, value):
                value["qty"] = 99
                expected["effects"] = 2
                return {"ok": True}
            def observe(self):
                return {"effects": 2}
        report = run_contract(factory_for(Adapter()),
                              [single(payload=payload, expected_state=expected)])
        self.assertEqual(payload, {"qty": 2})  # callback got a detached copy
        self.assertFalse(report["passed"])  # changed fixture did not rewrite the oracle

    def test_wrong_receipt_fails_even_when_state_matches(self):
        report = run_contract(factory_for(BasicAdapter()),
                              [single(expected_receipt={"ok": False})])
        step = report["cases"][0]["steps"][0]
        self.assertTrue(step["checks"]["state"])
        self.assertFalse(step["checks"]["expected_receipt"])
        self.assertFalse(report["passed"])

    def test_factory_lifecycle_failure_is_not_a_pass(self):
        @contextmanager
        def abnormal_close():
            yield BasicAdapter()
            raise RuntimeError("cleanup failed")
        report = run_contract(abnormal_close, [single()])
        self.assertEqual(report["steps_passed"], 1)
        self.assertEqual(report["cases"][0]["lifecycle"], "adapter_error")
        self.assertFalse(report["passed"])

    def test_cli_outputs_and_exit_codes(self):
        script = Path(__file__).resolve().parent / "contract_example.py"
        for args, expected, label in [([], 0, "reference"), (["--negative-control"], 1, "negative")]:
            with self.subTest(label=label):
                p = subprocess.run([sys.executable, str(script), *args],
                                   capture_output=True, text=True, timeout=15, check=False)
                self.assertEqual(p.returncode, expected, p.stderr)
                self.assertEqual(json.loads(p.stdout)["passed"], expected == 0)
                saved = script.parent / f"contract-{label}.json"
                self.assertEqual(p.stdout, saved.read_text())


if __name__ == "__main__":
    unittest.main()
