"""Run a small local demonstration of effect-contract checks."""
from __future__ import annotations

import argparse
import json
from contextlib import contextmanager

from . import Case, Step, __version__, run_contract


class DemoCounter:
    """Synthetic counter; no network, files, or external effects."""

    def __init__(self, negative: bool):
        self.effects = 0
        self.receipts: dict[tuple[str, str], dict] = {}
        self.negative = negative

    def invoke(self, scope: str, operation: str, payload: dict) -> dict:
        key = (scope, operation)
        if key in self.receipts:
            # The deliberately broken control returns the same receipt but repeats
            # the effect. This is an implementation defect, not a fake score.
            if self.negative:
                self.effects += 1
            return self.receipts[key].copy()
        self.effects += 1
        receipt = {"accepted": True}
        self.receipts[key] = receipt
        return receipt.copy()

    def observe(self) -> dict:
        return {"effects": self.effects, "receipts": len(self.receipts)}


def demo(negative: bool) -> dict:
    @contextmanager
    def factory():
        yield DemoCounter(negative)

    case = Case("repeat_effect", (
        Step("first", "sample", "op-1", {}, {"effects": 1, "receipts": 1},
             expected_receipt={"accepted": True}),
        Step("retry", "sample", "op-1", {}, {"effects": 1, "receipts": 1},
             same_receipt_as="first"),
    ))
    return run_contract(factory, (case,))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent-effect-check", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sample = sub.add_parser("demo", help="run a dependency-free synthetic effect check")
    sample.add_argument("--negative-control", action="store_true",
                        help="intentionally repeat the effect; expect exit 1")
    args = parser.parse_args(argv)
    report = demo(args.negative_control)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1
