# Contributing

The most helpful contribution is a small reproducible failure that the current
tests miss. Start with a scenario, rather than a proposed generic feature.

## Run the evidence locally

```sh
git clone https://github.com/tashudev/ai-engineering-toolkit.git
cd ai-engineering-toolkit/reliability-lab
python -m unittest -v
python benchmark.py --repeat 10
python mutation_check.py
```

Use Python 3.11 or later. The reliability lab is dependency-free and requires
no API key.

## Report a bug or propose a scenario

1. Name the invariant (e.g. a repeated request must not repeat its side effect).
2. Provide synthetic inputs and a minimal reproduction. Never include private
   customer data, credentials, or real payment/inventory actions.
3. Show the expected and observed outcome. Distinguish mock results from
   real-provider evaluations.
4. If fixing it, add a regression test that fails on the buggy implementation
   and passes after the change.
5. Keep pull requests narrow and disclose any AI assistance and testing limits.
   Changes to the workbench should regenerate its replay from actual fixtures.

New provider integration proposals should follow the
[evaluation protocol](reliability-lab/EVALUATION_PROTOCOL.md). Do not require
paid services to run the core suite.

## Starter contributions

Choose a small task that provides useful evidence rather than a cosmetic PR.

| Task | What to demonstrate |
| --- | --- |
| Reproduce a fault on your platform | Run `python quickcheck.py --scenario lost_ack --scenario conflict --json`; include Python and OS version, observed output, and any discrepancy. |
| Add a synthetic regression fixture | Choose a concrete agent/tool failure not already covered by the [fault matrix](reliability-lab/README.md#fault-matrix). Add assertions for attempts, committed effects, errors, and state; demonstrate failure before the fix and pass afterward. |
| Extend a mutation check | Break a new safeguard in a temporary copy, identify the precise assertion it violates, and show the unchanged baseline still passes. Never claim broad coverage from selected mutations. |

Run `python -m unittest test_quickcheck -v` for the six CLI regressions,
and `python -m unittest -v` before requesting review. The core suite needs
no external model, credentials, dependency downloads or paid service.
If you are testing a real model, keep provider-backed evidence separate
from the offline scenarios and document model version and configuration.
