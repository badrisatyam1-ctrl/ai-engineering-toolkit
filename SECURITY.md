# Security policy

The reliability lab is an offline educational simulator, not a production
agent framework or a sandbox for running untrusted Python. Only use the
included synthetic data and trusted callbacks. Do not connect real payment,
inventory or other side-effecting services to the examples.

## Boundaries and limitations

- The live demo binds IPv4 loopback; do not expose it to the public internet.
- JSON snapshots isolate model observations and tool inputs/results within the
  simulator. Invalid tool arguments and validator errors fail closed; raw
  exceptions are not logged in public telemetry.
- Idempotency in the fixture is in-memory and run-scoped. It does not survive a
  process restart or provide distributed or exactly-once delivery guarantees.
- Timeouts require cooperative asynchronous callbacks. They do not terminate
  arbitrary blocking code, and a production agent needs independent resource
  limits, authorization, durable deduplication and reconciliation.
- The optional local-model evaluator sends only built-in synthetic requests to
  literal loopback and refuses redirects. Use a trusted isolated model server,
  never a public service. Model text is data, not executable code. The optional
  approval replay assumes a trusted structured approval independent of the
  model; it does not infer consent or implement production authentication.
- The core lab uses the Python standard library. Optional model recipes have
  separate dependencies and model terms; review and pin those in a dedicated
  environment before use.

## Reporting an issue

Use GitHub's private vulnerability reporting if enabled for this repository.
If unavailable, open a minimal sanitized issue requesting a private channel;
do not include secrets, customer data, exploitable details or credentials.
A public reproducible fixture is welcome for non-sensitive defects. Describe
the affected commit, expected behavior and failing test. This student-led
project has no formal security-response guarantee or support SLA.

MIT licensing is not a security certification; see [the license](LICENSE).
