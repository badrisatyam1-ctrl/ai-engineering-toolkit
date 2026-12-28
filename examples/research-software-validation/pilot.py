"""Offline research-software validation pilot. No external data or models."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import fmean

# All values are synthetic. Unit labels are C or F, None means missing.
# Contract: arithmetic mean in Celsius of all nonmissing readings, including
# zero and duplicate observations; no intermediate rounding; None if empty.
def mean_c(rows, fault=None):
    values = []
    for value, unit in rows:
        if value is None or (fault == "drop_zero" and value == 0):
            continue
        if unit == "F":
            value = (value - 32) * 5 / 9 if fault != "no_conversion" else value
            if fault == "wrong_offset":
                value += 32 * 5 / 9
        elif unit != "C":
            raise ValueError("unknown unit")
        values.append(round(value) if fault == "early_round" else value)
    if fault == "deduplicate":
        values = list(dict.fromkeys(values))
    if not values:
        return None
    if fault == "first_only":
        return values[0]
    denominator = len(rows) if fault == "count_missing" else len(values)
    if fault == "mixed_units_as_c" and {unit for v, unit in rows if v is not None} == {"C", "F"}:
        values = [v for v, unit in rows if v is not None]
    return sum(values) / denominator


def equivalent_mean(rows):
    """Alternate valid control: convert and use a numerically stable mean."""
    nums = [v if u == "C" else (v - 32) / 1.8 for v, u in rows if v is not None]
    return fmean(nums) if nums else None


# Conventional example suite and contract-focused example suite, six cases each.
# Hand-computed expected values are explicit, not computed by either candidate.
# These suites and variants are illustrative, jointly designed, not blinded.
BASELINE = (
    ("one_c", [(20, "C")], 20),
    ("two_c", [(10, "C"), (30, "C")], 20),
    ("negative_c", [(-10, "C"), (10, "C")], 0),
    ("one_f", [(68, "F")], 20),
    ("empty", [], None),
    ("all_missing", [(None, "C"), (None, "F")], None),
)
REFERENCE = (
    ("mixed_units", [(20, "C"), (68, "F"), (32, "F")], 40 / 3),
    ("missing_denominator", [(None, "C"), (20, "C"), (None, "F")], 20),
    ("zero_is_observation", [(0, "C"), (30, "C"), (60, "C")], 30),
    ("fractional_conversion", [(33, "F"), (34, "F")], 5 / 6),
    ("negative_f", [(-40, "F"), (10, "C")], -15),
    ("multiplicity", [(0, "C"), (20, "C"), (20, "C")], 40 / 3),
)
FAULTS = (
    "no_conversion", "wrong_offset", "count_missing", "drop_zero",
    "first_only", "early_round", "deduplicate", "mixed_units_as_c",
)


def matches(actual, expected):
    if expected is None:
        return actual is None
    return actual is not None and math.isclose(actual, expected, rel_tol=0.0, abs_tol=1e-9)


def failures(candidate, suite):
    failed = []
    for name, rows, expected in suite:
        try:
            actual = candidate(list(rows))
            passed = matches(actual, expected)
        except (ArithmeticError, ValueError, TypeError):
            passed = False
        if not passed:
            failed.append(name)
    return failed


def evaluate():
    variants = [("canonical", "valid", mean_c), ("equivalent", "valid", equivalent_mean)]
    variants += [(name, "fault", lambda rows, name=name: mean_c(rows, name)) for name in FAULTS]
    detail = []
    for name, kind, candidate in variants:
        b = failures(candidate, BASELINE)
        r = failures(candidate, REFERENCE)
        detail.append({"variant": name, "kind": kind, "baseline_failures": b,
                       "reference_failures": r})
    summary = {}
    for condition in ("baseline", "reference", "union"):
        flagged = lambda row: bool(row["baseline_failures"] if condition == "baseline"
                                  else row["reference_failures"] if condition == "reference"
                                  else row["baseline_failures"] or row["reference_failures"])
        summary[condition] = {
            "detected_faults": sum(flagged(row) for row in detail if row["kind"] == "fault"),
            "total_faults": len(FAULTS),
            "false_positives": sum(flagged(row) for row in detail if row["kind"] == "valid"),
            "valid_controls": 2,
        }
    return {"protocol": "illustrative-synthetic-v1", "cases_per_suite": 6,
            "summary": summary, "detail": detail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare to archived result.")
    args = parser.parse_args()
    result = evaluate()
    if args.check:
        archive = json.loads(Path(__file__).with_name("results.json").read_text())
        if result != archive:
            raise SystemExit("Results differ from archive")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
