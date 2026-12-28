"""Strict JSON canonicalization shared by the lab and adapter contracts."""
from __future__ import annotations

import json
import math
from typing import Any

def _validate_json(value: Any) -> None:
    """Reject Python-only values before canonicalization can silently coerce them."""
    kind = type(value)
    if value is None or kind in (str, bool, int):
        return
    if kind is float and math.isfinite(value):
        return
    if kind is list:
        for item in value:
            _validate_json(item)
        return
    if kind is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("JSON object keys must be strings")
            _validate_json(item)
        return
    raise ValueError("not a JSON value")


def canonical(value: Any) -> str:
    _validate_json(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
