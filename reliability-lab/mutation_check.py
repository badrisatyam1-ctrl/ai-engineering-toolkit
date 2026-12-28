"""Probe whether reliability assertions catch deliberately broken safeguards.

All mutants run on temporary copies of the simulator. No production source is
edited and no external model, service, or credentials are involved.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Mutation:
    name: str
    before: str
    after: str
    test: str
    intent: str


MUTATIONS = (
    Mutation("drop_call_cache", "if call_id in calls:", "if False and call_id in calls:",
             "test_duplicate_call_uses_cache", "Repeated tool calls must not invoke the handler again."),
    Mutation("ignore_id_conflict", "if previous != fingerprint:", "if False and previous != fingerprint:",
             "test_conflicting_id_is_blocked", "A reused call ID with changed arguments must fail closed."),
    Mutation("retry_unsafe_effect", "if not tool.replay_safe:", "if False and not tool.replay_safe:",
             "test_unsafe_retry_refused_and_duplicate_does_not_restart", "An uncertain non-idempotent side effect must not be retried."),
    Mutation("break_retry_key", "tool.handler(snapshot(args), key)", "tool.handler(snapshot(args), key + str(attempt))",
             "test_lost_ack_exactly_once_in_simulator", "Retries must retain the same idempotency key."),
    Mutation("skip_argument_validation", "if valid is not True:", "if False and valid is not True:",
             "test_arguments_validated_before_effect", "Invalid arguments must never reach the handler."),
    Mutation("ignore_retry_budget", "if attempt >= self.policy.max_attempts:", "if attempt < self.policy.max_attempts:",
             "test_transient_retry", "A transient error should retry only as the policy permits."),
)


def mutate(source: str, mutation: Mutation) -> str:
    if source.count(mutation.before) != 1:
        raise ValueError(f"{mutation.name}: mutation anchor must occur exactly once")
    changed = source.replace(mutation.before, mutation.after, 1)
    compile(changed, "agentlab.py", "exec")
    return changed


def classify(returncode: int, output: str, test: str) -> str:
    """Only an assertion failure in the selected test counts as detection."""
    if returncode == 0 and "Ran 1 test" in output and output.rstrip().endswith("OK"):
        return "passed"
    if (returncode == 1 and f"FAIL: {test} (" in output
            and "Ran 1 test" in output and "FAILED (failures=1)" in output
            and "ERROR:" not in output):
        return "assertion_failed"
    return "harness_error"


def run_test(source: str, test: str) -> tuple[str, str]:
    with tempfile.TemporaryDirectory(prefix="agentlab-mutation-") as tmp:
        folder = Path(tmp)
        (folder / "agentlab.py").write_text(source, encoding="utf-8")
        shutil.copy2(HERE / "test_agentlab.py", folder / "test_agentlab.py")
        # The simulator now shares strict JSON normalization with the installed
        # package. Copy its trusted source into the isolated mutation directory.
        shutil.copytree(HERE / "agent_effects", folder / "agent_effects",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH="")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "-v", f"test_agentlab.ScenarioTests.{test}"],
                cwd=folder, env=env, capture_output=True, text=True, timeout=15,
            )
        except subprocess.TimeoutExpired:
            return "harness_error", "test subprocess exceeded its 15-second deadline"
        output = result.stdout + result.stderr
        return classify(result.returncode, output, test), output


def run() -> dict:
    original = (HERE / "agentlab.py").read_text(encoding="utf-8")
    rows = []
    for mutation in MUTATIONS:
        baseline, baseline_output = run_test(original, mutation.test)
        if baseline != "passed":
            rows.append({"mutation": mutation.name, "test": mutation.test, "status": "baseline_failed",
                         "detail": baseline_output})
            continue
        try:
            changed = mutate(original, mutation)
        except (ValueError, SyntaxError) as exc:
            rows.append({"mutation": mutation.name, "test": mutation.test, "status": "harness_error",
                         "detail": str(exc)})
            continue
        result, output = run_test(changed, mutation.test)
        status = {"assertion_failed": "detected", "passed": "survived", "harness_error": "harness_error"}[result]
        row = {"mutation": mutation.name, "test": mutation.test, "intent": mutation.intent, "status": status}
        if status == "detected":
            # Keep only the deterministic assertion text, not paths, timings,
            # traceback internals, or unrelated subprocess output.
            row["assertion"] = next(
                (line.removeprefix("AssertionError: ").strip()
                 for line in output.splitlines() if line.startswith("AssertionError: ")),
                "Selected regression assertion failed.",
            )
        if status == "harness_error":
            row["detail"] = output
        rows.append(row)
    return {
        "scope": "six deliberately selected synthetic source mutations; not comprehensive mutation coverage",
        "mutations": len(rows),
        "detected": sum(row["status"] == "detected" for row in rows),
        "results": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable evidence")
    parser.add_argument("--html", type=Path, help="write a self-contained report from this run")
    args = parser.parse_args()
    report = run()
    if args.html:
        from mutation_report import render
        args.html.write_text(render(report), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report["results"]:
            print(f"{row['status']:>16}  {row['mutation']} -> {row['test']}")
        print(f"{report['detected']}/{report['mutations']} targeted mutations detected")
    return 0 if report["detected"] == report["mutations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
