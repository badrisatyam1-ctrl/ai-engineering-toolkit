# Targeted mutation verification

Run date: 2026-12-27. Python 3.12.16. Offline synthetic simulator.

**6/6 targeted mutations detected**; unchanged baseline passed each selected test.

| Mutated safeguard | Detecting test | Result |
| --- | --- | --- |
| drop_call_cache | `test_duplicate_call_uses_cache` | detected |
| ignore_id_conflict | `test_conflicting_id_is_blocked` | detected |
| retry_unsafe_effect | `test_unsafe_retry_refused_and_duplicate_does_not_restart` | detected |
| break_retry_key | `test_lost_ack_exactly_once_in_simulator` | detected |
| skip_argument_validation | `test_arguments_validated_before_effect` | detected |
| ignore_retry_budget | `test_transient_retry` | detected |

Reproduce: `python mutation_check.py --json --html mutation-report.html` from this directory.

This is a curated six-mutation probe, not comprehensive mutation coverage or a real-model benchmark. Mutations execute only in temporary copies. Assertion failures are distinguished from syntax/import failures, timeouts and other harness errors. All existing tests, the 140-run benchmark, and replay artifact comparison were also rerun locally.
