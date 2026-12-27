# Crash recovery: a real persistence experiment

An agent can lose its connection after a tool commits a reservation. Retrying
with a new operation ID can duplicate the side effect. The original memory-only
simulator cannot survive a process restart. This independent example uses real
SQLite transactions to preserve a fictional local inventory effect and receipt.

Run from this directory with Python 3.11+:

```sh
python durable_tool.py demo
python -m unittest test_durable_tool -v
```

The command creates isolated temporary databases and starts a separate Python
process for each operation. A child terminates abruptly using `os._exit`
before or after commit. The parent inspects the actual persisted state, then
restarts the operation with the same caller-owned identity.

| Fault | Effects after child exits | Effects after retry | Final stock |
| --- | ---: | ---: | ---: |
| Before transaction commits | 0 | 1 | 8 |
| After transaction commits, before reply | 1 | 1 | 8 |

Initial stock is 10; the requested quantity is 2. [Download the interactive recovery report](durable-recovery.html) and open locally. The JSON evidence is
[durable-recovery.json](durable-recovery.json). The seven new tests also cover
16 concurrent retries, conflicting payloads, isolated operation namespaces,
cached insufficient-stock outcomes, and malformed input.

## Use the pattern in an agent

```python
from pathlib import Path
from durable_tool import init, reserve

db = Path("local-example.sqlite")
init(db)

# In a real caller, persist the operation identity *before* transmitting.
# Reuse exactly the same scope and operation ID after a lost acknowledgement.
receipt = reserve(db, "example", "reserve-001", 2)
assert receipt == reserve(db, "example", "reserve-001", 2)
```

The adapter serializes competing transactions with BEGIN IMMEDIATE. Inside the
transaction it checks the operation key and canonical payload fingerprint,
commits the local effect and receipt together, and replays an existing receipt
instead of executing a second effect. A reused ID with different arguments is
a conflict, not a new action. The caller must persist the stable ID independently;
the existing in-memory Agent generates a fresh run ID and is intentionally not
a durable orchestrator.

## What this establishes (and what it doesn't)

The experiment measures actual local SQLite transaction recovery from abruptly
terminated subprocesses, using fictional inventory. It is not a model benchmark,
remote API guarantee, power-loss/host-loss simulation, or distributed transaction.
Scope is a namespace, not authorization or tenant data isolation; inventory is
shared. Production requires authentication, access controls, retention,
resource limits, secure storage, error/reconciliation handling, and durable
caller operation identity. External effects require a provider's own idempotency
contract or reconciliation; a local receipt alone cannot make them atomic.
