"""Example consumer. Run with the locally built/installed wheel only."""
from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path

from agent_effects import Case, OperationConflict, Step, run_contract
from receipt_service import Conflict, ReceiptService


class Adapter:
    def __init__(self, path: Path, buggy: bool):
        self.path = path
        self.service = ReceiptService(path, buggy=buggy)

    def invoke(self, scope, operation, payload):
        try:
            return self.service.dispatch(scope, operation, payload["qty"])
        except Conflict:
            raise OperationConflict from None

    def observe(self):
        # Independently inspect committed rows from a fresh connection.
        with closing(sqlite3.connect(self.path)) as conn:
            count, quantity = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(qty), 0) FROM shipments"
            ).fetchone()
            receipts = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
        return {"shipments": count, "total_qty": quantity, "receipts": receipts}


CASES = (
    Case("shipment_retry", (
        Step("first", "example", "request-1", {"qty": 2},
             {"shipments": 1, "total_qty": 2, "receipts": 1},
             expected_receipt={"shipment_id": 1, "qty": 2}),
        Step("retry", "example", "request-1", {"qty": 2},
             {"shipments": 1, "total_qty": 2, "receipts": 1},
             same_receipt_as="first"),
        Step("changed", "example", "request-1", {"qty": 3},
             {"shipments": 1, "total_qty": 2, "receipts": 1}, outcome="conflict"),
    )),
)


def run(buggy: bool) -> dict:
    @contextmanager
    def factory():
        with tempfile.TemporaryDirectory() as tmp:
            yield Adapter(Path(tmp) / "fictional.sqlite", buggy)

    return run_contract(factory, CASES)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--buggy", action="store_true", help="exercise the deliberately defective service")
    args = parser.parse_args()
    report = run(args.buggy)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
