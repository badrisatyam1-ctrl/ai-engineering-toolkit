# Trust-boundary regression evidence

**The important distinction: a stable retry key is not enough if the request
can change beneath that key.**

The previous implementation passed its original test suite. An additional
boundary review found that validators and handlers shared mutable arguments,
and model callbacks received nested references into cached tool results.
Python's JSON encoder also silently coerces certain non-JSON values.

| Fault reproduced against previous main | Corrected result |
| --- | --- |
| Handler edits quantity before a transient retry | Both attempts observe quantity 2, not 2 then 99; key remains equal |
| Validator mutates input | Handler still receives original quantity 2 |
| Model mutates nested cached tool observation | Both returned observations retain remaining inventory 8 |
| Handler returns a mutable payload | Later payload mutation does not alter the recorded result |
| Numeric object key or tuple in arguments | Rejected before executing a handler |
| Numeric key in tool response | Invalid result, not silently coerced |
| Validator raises or returns a truthy non-boolean | No handler invocation; controlled failure, no raw exception in telemetry |
| NaN/infinite timeouts or non-integer/bool limits | Configuration rejected |
| Escaped Unicode identifier | Remains stable and excluded from public telemetry (baseline control) |

## Reproduce

From the repository root:

```sh
python -m unittest discover -s reliability-lab -p 'test_boundary.py' -v
python -m unittest discover -s reliability-lab -v
cd reliability-lab
python benchmark.py --repeat 10
python mutation_check.py
```

The new 11 test methods were run against the prior MIT-licensed main
(`13bad63c86e06877260f772a0b3a0c94cc1d574f`) first: ten methods did not pass,
including six failing policy subcases and one callback exception; one
Unicode control passed. After hardening, all 11 methods pass. The 14 existing
synthetic scenarios retain their original outcomes, and both generated HTML
reports remain byte-identical. Python 3.12.16 was used locally.

These are local synthetic regression tests, not a third-party security audit,
production resilience result, or certification. The simulator trusts the
Python code executing in callbacks; JSON snapshots prevent accidental aliasing
and coercion, not arbitrary malicious in-process code.
