"""Educational SQLite adapter: persist a fictional inventory effect and receipt atomically.

Caller-owned operation IDs must be durably retained before sending a request.
This is not a production agent runtime or a general external-action guarantee.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from agentlab import canonical, valid_reservation


class Conflict(ValueError):
    """An operation ID was reused with a different request."""


def connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path, timeout=5, isolation_level=None)


def init(path: Path) -> None:
    conn = connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY CHECK(id=1), stock INTEGER NOT NULL CHECK(stock>=0), effects INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS receipts (scope TEXT NOT NULL, operation TEXT NOT NULL, fingerprint TEXT NOT NULL, receipt TEXT NOT NULL, PRIMARY KEY(scope, operation))")
        conn.execute("INSERT OR IGNORE INTO inventory VALUES(1,10,0)")
        conn.commit()
    finally:
        conn.close()


def reserve(path: Path, scope: str, operation: str, quantity: int,
            *, crash: str = "") -> dict:
    if not all(type(v) is str and 0 < len(v) <= 128 for v in (scope, operation)):
        raise ValueError("invalid operation identity")
    if not valid_reservation({"qty": quantity}):
        raise ValueError("invalid quantity")
    if crash not in ("", "before_commit", "after_commit"):
        raise ValueError("invalid fault")
    fingerprint = hashlib.sha256(canonical({"tool": "reserve", "qty": quantity}).encode()).hexdigest()
    conn = connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT fingerprint, receipt FROM receipts WHERE scope=? AND operation=?", (scope, operation)).fetchone()
        if row:
            if row[0] != fingerprint:
                raise Conflict("operation ID already used for different arguments")
            receipt = json.loads(row[1])
            conn.commit()
            return receipt
        stock, _ = conn.execute("SELECT stock, effects FROM inventory WHERE id=1").fetchone()
        if quantity > stock:
            receipt = {"reserved": 0, "reason": "insufficient_stock", "remaining": stock}
        else:
            receipt = {"reserved": quantity, "remaining": stock - quantity}
            conn.execute("UPDATE inventory SET stock=stock-?, effects=effects+1 WHERE id=1", (quantity,))
        conn.execute("INSERT INTO receipts VALUES(?,?,?,?)", (scope, operation, fingerprint, canonical(receipt)))
        if crash == "before_commit":
            os._exit(71)
        conn.commit()
        if crash == "after_commit":
            os._exit(72)
        return receipt
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def state(path: Path) -> dict:
    conn = connect(path)
    try:
        stock, effects = conn.execute("SELECT stock, effects FROM inventory WHERE id=1").fetchone()
        receipts = conn.execute("SELECT count(*) FROM receipts").fetchone()[0]
        return {"stock": stock, "effects": effects, "receipts": receipts}
    finally:
        conn.close()


def child(path: Path, fault: str = "", quantity: int = 2, operation: str = "reserve-001") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(Path(__file__).resolve()), "reserve",
                           str(path), "example", operation, str(quantity), "--fault", fault],
                          text=True, capture_output=True, timeout=15)


def experiment() -> dict:
    results = {}
    for fault, expected_exit, expected_after_crash in (
        ("before_commit", 71, {"stock": 10, "effects": 0, "receipts": 0}),
        ("after_commit", 72, {"stock": 8, "effects": 1, "receipts": 1}),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "example.sqlite"
            init(db)
            first = child(db, fault)
            if first.returncode != expected_exit:
                raise RuntimeError(f"unexpected fault exit: {first.returncode}")
            interrupted = state(db)
            replay = child(db)
            if replay.returncode != 0:
                raise RuntimeError("replay failed")
            receipt = json.loads(replay.stdout)
            final = state(db)
            if interrupted != expected_after_crash or final != {"stock": 8, "effects": 1, "receipts": 1} or receipt != {"reserved": 2, "remaining": 8}:
                raise RuntimeError("effect/receipt invariant violated")
            results[fault] = {"child_exit": first.returncode, "after_interruption": interrupted, "retry_receipt": receipt, "final": final}
    return {"experiment": "actual subprocess termination and SQLite transaction recovery; fictional inventory", "cases": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run isolated crash/retry experiments")
    cmd = sub.add_parser("reserve", help="internal fixture command")
    cmd.add_argument("database", type=Path)
    cmd.add_argument("scope")
    cmd.add_argument("operation")
    cmd.add_argument("qty", type=int)
    cmd.add_argument("--fault", choices=["", "before_commit", "after_commit"], default="")
    args = parser.parse_args()
    if args.command == "demo":
        print(json.dumps(experiment(), indent=2, sort_keys=True))
    else:
        print(json.dumps(reserve(args.database, args.scope, args.operation, args.qty, crash=args.fault), sort_keys=True))


if __name__ == "__main__":
    main()
