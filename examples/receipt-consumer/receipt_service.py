"""Separate, disposable SQLite service with a deliberate replay defect."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path


class Conflict(Exception):
    pass


class ReceiptService:
    def __init__(self, path: Path, *, buggy: bool):
        self.path = path
        self.buggy = buggy
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.executescript(
                "CREATE TABLE shipments(id INTEGER PRIMARY KEY, qty INTEGER NOT NULL);"
                "CREATE TABLE requests(scope TEXT, operation TEXT, qty INTEGER, receipt TEXT,"
                "PRIMARY KEY(scope, operation));"
            )

    def dispatch(self, scope: str, operation: str, qty: int) -> dict:
        if type(qty) is not int or qty <= 0:
            raise ValueError("invalid quantity")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute(
                "SELECT qty, receipt FROM requests WHERE scope=? AND operation=?",
                (scope, operation),
            ).fetchone()
            if prior:
                if prior[0] != qty:
                    raise Conflict("operation identity reused with changed quantity")
                if self.buggy:
                    # Negative control: replay the original receipt, but dispatch
                    # again. A response-only test cannot detect the extra shipment.
                    conn.execute("INSERT INTO shipments(qty) VALUES(?)", (qty,))
                return json.loads(prior[1])
            cursor = conn.execute("INSERT INTO shipments(qty) VALUES(?)", (qty,))
            receipt = {"shipment_id": cursor.lastrowid, "qty": qty}
            conn.execute("INSERT INTO requests VALUES(?,?,?,?)",
                         (scope, operation, qty, json.dumps(receipt)))
            return receipt
