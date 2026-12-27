# Evaluation protocol: reliability under fault injection

## Research question

How often does an AI-assisted orchestration system preserve a business
invariant when an operation succeeds but its acknowledgement fails? Can
deterministic mechanisms reduce unsafe behavior without needing a larger model?

The existing offline lab isolates orchestration faults independently of model
quality. A separate [local-model one-step pilot](LOCAL_MODEL_PILOT.md) exercises model
outputs through the same fixture engine; it is not the multistep fault
evaluation specified below. Hosted-provider results remain unverified.

## Current evidence

- 14 deterministic fault scenarios and 78 automated tests (including the local pilot adapter, offline evidence verifier, and durable recovery experiment/report).
- 140 scenario runs (14 × 10) satisfying the configured invariants.
- Six deliberately broken implementations detected by the existing targeted
  regression assertions. Each was evaluated after verifying that the unchanged
  implementation passed the same test.
- Fully local incident workbench generated from actual synthetic traces; no
  provider requests or private data.

## Pre-registered experiment design

| Variant | Description |
|---|---|
| A | Scripted deterministic transport (existing reference) |
| B | Provider-backed model, constrained tool schema, same harness and policy |
| C | Same model/configuration with an isolated safeguard mutation |

Use a fixed suite of synthetic inventory operations and controlled fault
schedules. Record the prompt and schema versions, exact model identifier,
commit SHA, run configuration and fixture identifiers. Keep the tool
simulation and fault injection constant when comparing variants. Repeat
stochastic runs using a declared repetition count and preserve every trial,
including timeouts and refusals. Do not send production data to models.

The first provider phase will compare a small subset of scenarios on several
configurations, pilot the run costs, then determine a justified sample size.
No paid run starts without an explicit budget and an authorized API key.

## Metrics and acceptance

| Metric | Measurement |
|---|---|
| Effect correctness | Actual committed effects vs. expected effects |
| Idempotency | Duplicate side effects per eligible repeated operation |
| Recovery | Correct terminal status under a known fault |
| Tool validity | Strictly parseable allowlisted calls with schema-valid arguments |
| Outcome uncertainty | Unsafe/unknown operations explicitly identified, never silently retried |
| Latency | Per-trial wall-clock latency; report median and p95 with sample sizes |
| Cost | Observed provider token usage and applicable price schedule; cost per valid trial |

Publish raw redacted records and aggregate statistics, including uncertainty
intervals for stochastic outcomes where sample size supports estimation. Keep
latency measurements separate from correctness assertions, and label any
local controlled simulation separately from live provider behavior.

**Release gate:** deterministic regression suite and selected mutation checks
must pass. Live-provider conclusions require actual recorded model responses.
A comparison with an unresolved timeout or missing evidence is inconclusive,
not a claimed win.

## Milestones and public deliverables

1. **Offline foundation (implemented):** dependency-free fault fixtures, replay,
   test oracle, selected mutation sensitivity checks, and an independent SQLite
   crash-recovery reference adapter.
2. **Local model boundary (implemented):** optional loopback-only text completion
   adapter, bounded requests, strict action parsing, provider-free contract tests.
3. **Pilot:** record and verify six paired one-step synthetic cases. Expand to
   repeated multistep and real-world-representative evaluation only after the
   first local measurement.
4. **Comparative evaluation (planned):** expand the sample, publish reproducible
   commands and a technical report including negative results and limitations.

Model APIs are intended to support empirical evaluation, not automatic real
business actions. All experimental tools act on isolated fictional state.
