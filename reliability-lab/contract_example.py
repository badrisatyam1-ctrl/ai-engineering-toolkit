"""Run the reusable effect contract against the repository's real SQLite adapter."""
from __future__ import annotations

import argparse
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path

import durable_tool as durable
from effect_contract import Case, OperationConflict, Step, run_contract


def state(stock: int, effects: int, receipts: int) -> dict:
    return {"stock": stock, "effects": effects, "receipts": receipts}


def reservation(name, scope, operation, quantity, stock, effects, receipts,
                *, outcome="return", receipt=None, same=None):
    return Step(name, scope, operation, {"qty": quantity}, state(stock, effects, receipts),
                outcome=outcome, expected_receipt=receipt, same_receipt_as=same)


CASES = (
    Case("retry_after_another_operation", (
        reservation("first", "scope-a", "op-1", 2, 8, 1, 1,
                    receipt={"reserved": 2, "remaining": 8}),
        reservation("other", "scope-a", "op-2", 1, 7, 2, 2,
                    receipt={"reserved": 1, "remaining": 7}),
        reservation("replay", "scope-a", "op-1", 2, 7, 2, 2, same="first"),
    )),
    Case("changed_payload_conflicts", (
        reservation("first", "scope-a", "op-1", 2, 8, 1, 1,
                    receipt={"reserved": 2, "remaining": 8}),
        reservation("changed", "scope-a", "op-1", 3, 8, 1, 1, outcome="conflict"),
    )),
    Case("scope_and_operation_identity", (
        reservation("first", "scope-a", "op-1", 2, 8, 1, 1,
                    receipt={"reserved": 2, "remaining": 8}),
        reservation("different_scope", "scope-b", "op-1", 2, 6, 2, 2,
                    receipt={"reserved": 2, "remaining": 6}),
        reservation("different_operation", "scope-a", "op-2", 2, 4, 3, 3,
                    receipt={"reserved": 2, "remaining": 4}),
    )),
    Case("terminal_receipt_is_cached", (
        reservation("first", "scope-a", "op-1", 9, 1, 1, 1,
                    receipt={"reserved": 9, "remaining": 1}),
        reservation("rejected", "scope-a", "op-2", 2, 1, 1, 2,
                    receipt={"reserved": 0, "reason": "insufficient_stock", "remaining": 1}),
        reservation("replay_rejection", "scope-a", "op-2", 2, 1, 1, 2, same="rejected"),
    )),
)


class SQLiteAdapter:
    def __init__(self, db: Path):
        self.db = db

    def invoke(self, scope, operation, payload):
        try:
            return durable.reserve(self.db, scope, operation, payload["qty"])
        except durable.Conflict:
            raise OperationConflict from None

    def observe(self):
        # Read actual local SQLite state, rather than trust the tool reply.
        return durable.state(self.db)


class DuplicateEffectControl(SQLiteAdapter):
    """Intentionally wrong adapter: a replay returns the same receipt but writes again."""
    def __init__(self, db: Path):
        super().__init__(db)
        self.seen = set()

    def invoke(self, scope, operation, payload):
        receipt = super().invoke(scope, operation, payload)
        key = scope, operation
        if key in self.seen:
            durable.reserve(self.db, scope, operation + "-broken-duplicate", payload["qty"])
        self.seen.add(key)
        return receipt


def sqlite_factory(negative=False):
    @contextmanager
    def factory():
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "synthetic.db"
            durable.init(db)
            yield (DuplicateEffectControl if negative else SQLiteAdapter)(db)
    return factory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-control", action="store_true",
                        help="intentionally repeat the effect without changing its receipt; expect exit 1")
    args = parser.parse_args()
    report = run_contract(sqlite_factory(args.negative_control), CASES)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
