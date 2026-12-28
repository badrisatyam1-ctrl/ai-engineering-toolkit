# Research-software validation: a small reproducible pilot

**A script can pass its tests and still produce a scientifically wrong answer.**

Consider the synthetic observations 20 °C, 68 °F and 32 °F.
Their mean is 13⅓ °C after normalisation, not 40 °C (the raw numeric mean).
A conventional example suite might test each unit separately but never combine them.

This self-contained teaching pilot illustrates why separate scientific
contracts are worth investigating. It is intentionally small, not a
claim about the effectiveness of AI-generated tests in general.

## Run it

Requires Python 3.11+; standard library only; no network, secrets, or
external datasets.

```sh
cd examples/research-software-validation
python -m unittest -v
python pilot.py --check
```

The second command compares the computed per-case record with the archived
[results.json](results.json) and exits nonzero on any discrepancy. It runs all
10 implementations against both case sets (120 case–implementation executions).
The verification tests also compare expected results with exact rational
arithmetic, check both valid implementations, check observable faults, and
check order invariance.

## What was measured

Contract: return the arithmetic mean in Celsius of all nonmissing
observations; retain zeros and duplicate observations; do not round
intermediate values; return None when all observations are missing.
Inputs contain only finite numbers and C/F unit labels.

| Suite (six cases each) | Faulty variants detected (out of eight) | Valid variants incorrectly rejected (out of two) |
|---|---:|---:|
| Conventional examples | 3/8 | 0/2 |
| Contract-focused examples | 8/8 | 0/2 |
| Union (twelve cases) | 8/8 | 0/2 |

The eight single-fault variants include incorrect unit conversion/offset,
wrong missing-value denominator, zero removal, selecting the first result,
premature rounding, deduplication, and treating mixed units as raw numbers.
Two separate valid implementations serve as negative controls.
A fault is counted once if at least one case fails; an incorrect rejection
of either valid implementation is a false positive. The archive preserves
the actual failing case IDs, not merely the aggregate.

## What this does and does not establish

- It demonstrates the mechanics of a paired mutation experiment using
  fixed cases and a separately implemented rational-arithmetic oracle.
- Cases and mutations were designed together with AI assistance. This is
  **not** blinded, preregistered, independently human-reviewed, representative,
  or a comparison of model-generated suites. The conventional suite is an
  illustrative weaker comparator, not a real-world benchmark.
- No live model, research partner, field data, medical workflow, or adoption
  claim is involved. Detection of selected faults is not scientific correctness.
- A follow-on study would freeze specifications and faults before revealing
  only the task and canonical implementation to each model, generate suites
  independently, record settings, include more diverse scientific pipelines
  and valid controls, and publish all outcomes including null results.
  This pilot is completed preliminary evidence; it is not a funded deliverable.

All code and synthetic examples are covered by the repository MIT license.
