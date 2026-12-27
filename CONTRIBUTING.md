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
