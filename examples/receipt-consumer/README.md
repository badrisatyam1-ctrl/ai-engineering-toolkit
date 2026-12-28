# External consumer: fictional shipment receipts

This is a separate, intentionally small consumer of the released
`tashudev-agent-effects` wheel. The service is not part of the wheel and does
not import the toolkit's existing inventory simulator. It uses a new SQLite
database for each case and returns receipts from a different implementation.

## Reproduce in a fresh environment

Build the wheel from the repository root, then copy the consumer into a
separate directory and install from the wheel (no runtime dependencies):

```sh
python -m pip wheel --no-deps . -w dist
python -m venv /tmp/agent-effects-demo
/tmp/agent-effects-demo/bin/python -m pip install --no-index --no-deps dist/*.whl
cp -R examples/receipt-consumer /tmp/receipt-consumer
cd /tmp/receipt-consumer
/tmp/agent-effects-demo/bin/python check_receipt_service.py --buggy # exits 1
/tmp/agent-effects-demo/bin/python check_receipt_service.py         # exits 0
```

Use your venv's corresponding `Scripts/python.exe` on Windows. These commands
are suitable for disposable paths you control; do not overwrite another
directory. The test creates its own temporary database. No customer data,
network, API key, real shipments or paid service are used.

| Verification | Deliberately defective service | Corrected service |
| --- | --- | --- |
| First shipment | Pass | Pass |
| Repeated ID returns same receipt | Pass | Pass |
| No duplicate shipment effect after retry | Fail | Pass |
| Changed quantity is rejected without additional effect | State still wrong from earlier retry | Pass |
| Complete contract | 1/3 steps; exit 1 | 3/3 steps; exit 0 |

The broken service returns the first shipment ID but inserts an extra row.
A receipt-only comparison therefore passes, while a fresh database connection
observes too many shipments and an incorrect total quantity. The fixed service
returns the stored receipt before inserting another shipment. The evidence in
[before.json](before.json) and [after.json](after.json) comes from the two
executions against the installed wheel. This is an independently implemented
sample, **not** an independent user's feedback or an externally deployed app.
