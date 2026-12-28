# v0.1.0 — reusable agent effect contracts

The first versioned package targets a narrow developer need: test whether an
agent tool's receipt agrees with its actual committed local side effects.

- `agent_effects` exposes `Case`, `Step`, `OperationConflict` and
  `run_contract` as a small Python 3.11+ API.
- Build a local wheel; the package has zero runtime dependencies. The CLI
  `agent-effect-check demo` returns JSON and an exit status. Its deliberate
  negative control must fail; it does not measure model accuracy.
- The existing offline harness retains its compatibility imports, 14 fault
  scenarios, SQLite crash experiment, mutation checks and evidence.
- A separate sample receipt service installed the wheel in a clean environment.
  The defective version returned the same receipt but committed a duplicate
  shipment; it passed only 1/3 steps, versus 3/3 for the corrected version.
- The complete repository suite contains 99 tests. Hosted CI builds and installs
  the distribution and verifies the independent sample's positive and negative
  evidence.

See [usage](README.md), [API contract](reliability-lab/EFFECT_CONTRACT.md),
and [external consumer](examples/receipt-consumer/README.md).

## Limits

Early, experimental release. Trusted local callbacks only: not a sandbox,
production reliability guarantee, provider conformance test, or benchmark
leaderboard. The independent state observer is supplied by the consumer.
No provider credentials or actual shipments are used. No PyPI publication or
external adoption is claimed. Original work is MIT-licensed; third-party
reference materials retain their own terms.
