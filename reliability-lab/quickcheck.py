"""Run a small, selectable offline reliability check with real fixture evidence."""
from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence

from agentlab import SCENARIOS
from demo import capture


async def run_checks(names: Sequence[str]) -> dict:
    cases = []
    for name in names:
        evidence = await capture(name)
        cases.append({"scenario": name, **evidence})
    return {"scope": "synthetic offline fixtures",
            "passed": all(case["passed"] for case in cases), "cases": cases}


def render_text(report: dict) -> str:
    lines = ["Scope: synthetic offline fixtures (not production or LLM reliability)"]
    for case in report["cases"]:
        lines.append(f"{'PASS' if case['passed'] else 'FAIL'} {case['scenario']}")
        for check in case["checks"]:
            expected = json.dumps(check["expected"], ensure_ascii=True)
            observed = json.dumps(check["observed"], ensure_ascii=True)
            lines.append(f"  {'ok' if check['passed'] else 'FAIL'} "
                         f"{check['label']}: expected={expected}; observed={observed}")
    passed = sum(case["passed"] for case in report["cases"])
    lines.append(f"{passed}/{len(report['cases'])} scenarios passed")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--scenario", choices=SCENARIOS, action="append",
                        help="run one scenario (repeat to select more)")
    select.add_argument("--all", action="store_true", help="run all fixture scenarios")
    select.add_argument("--list", action="store_true", help="list available scenarios")
    parser.add_argument("--json", action="store_true", help="emit machine-readable evidence")
    args = parser.parse_args(argv)
    if args.list:
        if args.json:
            parser.error("--list cannot be combined with --json")
        print("\n".join(SCENARIOS))
        return 0
    names = SCENARIOS if args.all else tuple(dict.fromkeys(args.scenario or ["lost_ack"]))
    report = asyncio.run(run_checks(names))
    print(json.dumps(report, indent=2, sort_keys=True) if args.json else render_text(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
