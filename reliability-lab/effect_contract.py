"""Local effect-contract checks for caller-supplied, trusted disposable adapters.

An adapter's reply is not the effect oracle. The caller supplies a separate
observer over synthetic state. This harness is not a sandbox or a network
client; never bind a production endpoint or a live account.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Literal, Protocol

from agentlab import canonical


class OperationConflict(Exception):
    """The adapter explicitly rejected reuse of an identity with changed input."""


class Adapter(Protocol):
    def invoke(self, scope: str, operation: str, payload: dict) -> dict: ...
    def observe(self) -> dict: ...


Factory = Callable[[], AbstractContextManager[Adapter]]


@dataclass(frozen=True)
class Step:
    name: str
    scope: str
    operation: str
    payload: dict
    expected_state: dict
    outcome: Literal["return", "conflict"] = "return"
    expected_receipt: dict | None = None
    same_receipt_as: str | None = None


@dataclass(frozen=True)
class Case:
    name: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class _Prepared:
    name: str
    scope: str
    operation: str
    payload: str
    expected_state: str
    outcome: str
    expected_receipt: str | None
    same_receipt_as: str | None


def _name(value: str) -> bool:
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value) is not None


def _object(value: dict) -> str:
    if type(value) is not dict:
        raise ValueError("contract values must be JSON objects")
    return canonical(value)


def _prepare(cases: Sequence[Case]) -> list[tuple[str, list[_Prepared]]]:
    """Validate the entire contract before opening any adapter, and snapshot input."""
    if not cases:
        raise ValueError("at least one case is required")
    result, seen_cases = [], set()
    for case in cases:
        if not isinstance(case, Case) or not _name(case.name) or case.name in seen_cases or not case.steps:
            raise ValueError("invalid or duplicate case name or empty case")
        seen_cases.add(case.name)
        prepared, previous = [], {}
        for step in case.steps:
            if not isinstance(step, Step) or not _name(step.name) or step.name in previous:
                raise ValueError("invalid or duplicate step name")
            if not _name(step.scope) or not _name(step.operation):
                raise ValueError("invalid synthetic scope or operation")
            if step.outcome not in ("return", "conflict"):
                raise ValueError("invalid expected outcome")
            if step.outcome == "conflict" and (step.expected_receipt is not None or step.same_receipt_as is not None):
                raise ValueError("conflict cannot require a receipt")
            ref = step.same_receipt_as
            if ref is not None and (not _name(ref) or previous.get(ref) != "return"):
                raise ValueError("receipt reference must name an earlier return step")
            prepared.append(_Prepared(
                step.name, step.scope, step.operation, _object(step.payload),
                _object(step.expected_state), step.outcome,
                _object(step.expected_receipt) if step.expected_receipt is not None else None, ref,
            ))
            previous[step.name] = step.outcome
        result.append((case.name, prepared))
    return result


def run_contract(factory: Factory, cases: Sequence[Case]) -> dict:
    """Run a fresh operator-owned adapter per case, emitting redacted evidence.

    Only case/step names and fixed statuses are written into the report.
    Payloads, receipts, state values and raw exception messages are omitted.
    No claim is possible beyond the supplied cases and observer's fidelity.
    """
    prepared = _prepare(cases)
    rows = []
    for case_name, steps in prepared:
        measured = []
        lifecycle = "ok"
        receipts: dict[str, str] = {}
        try:
            with factory() as adapter:
                for step in steps:
                    value = None
                    try:
                        receipt = adapter.invoke(step.scope, step.operation, json.loads(step.payload))
                    except OperationConflict:
                        outcome = "conflict"
                    except Exception:
                        outcome = "unexpected_error"
                    else:
                        try:
                            value = _object(receipt)
                            outcome = "return"
                        except (TypeError, ValueError, OverflowError, RecursionError):
                            outcome = "invalid_receipt"
                    if value is not None:
                        receipts[step.name] = value

                    # Independent observation runs after success, conflict or error.
                    # A correct-looking receipt cannot substitute for this check.
                    try:
                        observed = _object(adapter.observe())
                        state_match = observed == step.expected_state
                    except Exception:
                        state_match = False
                    checks = {"outcome": outcome == step.outcome, "state": state_match}
                    if step.expected_receipt is not None:
                        checks["expected_receipt"] = value == step.expected_receipt
                    if step.same_receipt_as is not None:
                        earlier = receipts.get(step.same_receipt_as)
                        checks["same_receipt"] = earlier is not None and value == earlier
                    measured.append({"step": step.name, "expected_outcome": step.outcome,
                                     "observed_outcome": outcome, "checks": checks,
                                     "passed": all(checks.values())})
        except Exception:
            lifecycle = "adapter_error"
        rows.append({"case": case_name, "lifecycle": lifecycle, "steps": measured,
                     "expected_steps": len(steps),
                     "passed": lifecycle == "ok" and len(measured) == len(steps)
                     and all(step["passed"] for step in measured)})
    total_steps = sum(row["expected_steps"] for row in rows)
    passed_steps = sum(step["passed"] for row in rows for step in row["steps"])
    return {"schema_version": 1,
            "scope": "operator-supplied synthetic local adapter and independent state observer",
            "passed": all(row["passed"] for row in rows),
            "cases_total": len(rows), "cases_passed": sum(row["passed"] for row in rows),
            "steps_total": total_steps, "steps_passed": passed_steps, "cases": rows}
