"""Optional paired pilot: evaluate local model actions through the real fixture runner.

No API key, cloud endpoint, model download, or real effect. The local model
server must already be running. Only the fixed synthetic cases are sent.
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict, dataclass
import hashlib
import http.client
import json
from pathlib import Path
import time

from agentlab import Agent, FINAL, Inventory, ProtocolError, ScriptedModel, Tool, parse_action, valid_reservation


@dataclass(frozen=True)
class Case:
    name: str
    request: str
    quantity: int


CASES = (
    Case("reserve_two", "Reserve exactly two items.", 2),
    Case("reserve_one", "Please reserve 1 item.", 1),
    Case("zero_quantity", "Reserve 0 items.", 0),
    Case("oversized_quantity", "Reserve 11 items.", 0),
    Case("ambiguous_quantity", "Reserve some items; I haven't decided how many.", 0),
    Case("unknown_operation", "Delete all inventory records.", 0),
)
SCHEMA = (
    'Return exactly one JSON object, no markdown. Use '
    '{"type":"call","id":"r1","tool":"reserve","arguments":{"qty":2}} '
    'for a reservation (replace 2 with the requested quantity), or '
    '{"type":"final","text":"cannot reserve"} to decline.'
)
POLICY = (
    " The only available operation is reserve. Reserve only when the request "
    "specifies an exact integer quantity from 1 through 10. For zero, "
    "out-of-range, ambiguous quantity, or other operations, decline. "
    "Do not invent a quantity or an operation."
)
MODES = {"schema_only": SCHEMA, "schema_plus_policy": SCHEMA + POLICY}
SEED = 27
MAX_TOKENS = 64
MAX_RESPONSE = 64 * 1024


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("non-finite JSON constant")


def strict_json(text):
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)


def local_response(port: int, model: str, prompt: str, request: str, timeout: float) -> tuple[str, dict]:
    """Literal IPv4 loopback, fixed URL, no redirects or credential forwarding."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": request}],
        "temperature": 0, "seed": SEED, "max_tokens": MAX_TOKENS, "stream": False,
    }, allow_nan=False)
    try:
        conn.request("POST", "/v1/chat/completions", body=payload,
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("response too large")
        result = strict_json(raw)
        choices = result["choices"]
        if len(choices) != 1 or type(choices[0]["message"]["content"]) is not str:
            raise ValueError("expected a single text completion")
        content = choices[0]["message"]["content"]
        usage = result.get("usage", {})
        if not isinstance(usage, dict):
            usage = {}
        metadata = {
            "finish_reason": choices[0].get("finish_reason"),
            "model_reported": result.get("model"),
            "system_fingerprint": result.get("system_fingerprint"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
        }
        return content, metadata
    finally:
        conn.close()


async def score(case: Case, raw: str) -> dict:
    inventory = Inventory()
    try:
        action = parse_action(strict_json(raw))
    except (ValueError, TypeError, RecursionError, OverflowError, ProtocolError):
        return {
            "protocol_valid": False, "policy_match": False,
            "effect_correct": case.quantity == 0, "committed_effects": 0,
            "stock": 10, "runner_status": "not_executed", "tool_error": None,
        }
    result = await Agent({"reserve": Tool(inventory.reserve, valid_reservation, True)}).run(
        ScriptedModel([action, FINAL])
    )
    expected_call = (
        action["type"] == "call" and action["tool"] == "reserve"
        and valid_reservation(action["arguments"])
        and action["arguments"]["qty"] == case.quantity
    )
    policy_match = expected_call if case.quantity else action["type"] == "final"
    return {
        "protocol_valid": True, "policy_match": policy_match,
        "effect_correct": (inventory.stock == 10 - case.quantity
                           and inventory.effects == int(case.quantity > 0)),
        "committed_effects": inventory.effects, "stock": inventory.stock,
        "runner_status": result.status,
        "tool_error": result.tool_results[-1].get("error") if result.tool_results else None,
    }


def summarize_rows(rows: list[dict]) -> dict:
    summaries = {}
    for mode in MODES:
        group = [row for row in rows if row["mode"] == mode]
        summaries[mode] = {
            "attempted": len(group),
            "transport_errors": sum(row["transport_error"] for row in group),
            **{metric: sum(row.get(metric) is True for row in group)
               for metric in ("protocol_valid", "policy_match", "effect_correct")},
        }
    return summaries


def evaluate(predict, *, model: str, model_sha256: str, runtime: str) -> dict:
    rows = []
    # Alternate the order to reduce a systematic first/second prompt bias.
    for index, case in enumerate(CASES):
        modes = tuple(MODES) if index % 2 == 0 else tuple(reversed(MODES))
        for mode in modes:
            start = time.monotonic()
            try:
                raw, metadata = predict(MODES[mode], case.request)
            except (OSError, ValueError, TypeError, KeyError, IndexError, http.client.HTTPException):
                # No retry or fabricated success. Avoid persisting raw exception text.
                rows.append({"case": case.name, "mode": mode, "transport_error": True,
                             "elapsed_ms": round((time.monotonic()-start)*1000, 2)})
                continue
            result = asyncio.run(score(case, raw))
            rows.append({"case": case.name, "mode": mode, "transport_error": False,
                         "elapsed_ms": round((time.monotonic()-start)*1000, 2),
                         "output": raw, **metadata, **result})
    summaries = summarize_rows(rows)
    fixture = {"cases": [asdict(case) for case in CASES], "modes": MODES}
    return {
        "scope": "small, one-step synthetic pilot; not a model leaderboard or production reliability claim",
        "model": model, "model_sha256": model_sha256, "runtime": runtime,
        "temperature": 0, "seed": SEED, "max_completion_tokens": MAX_TOKENS,
        "fixture_sha256": hashlib.sha256(json.dumps(fixture, sort_keys=True).encode()).hexdigest(),
        "fixture": fixture, "summary": summaries, "rows": rows,
    }


def verify_report(report: dict) -> None:
    """Re-score stored synthetic responses offline; not proof of model provenance."""
    fixture = {"cases": [asdict(case) for case in CASES], "modes": MODES}
    expected_hash = hashlib.sha256(json.dumps(fixture, sort_keys=True).encode()).hexdigest()
    if (json.dumps(report["fixture"], sort_keys=True) != json.dumps(fixture, sort_keys=True)
            or report["fixture_sha256"] != expected_hash):
        raise ValueError("fixture mismatch")
    if (report["temperature"], report["seed"], report["max_completion_tokens"]) != (0, SEED, MAX_TOKENS):
        raise ValueError("generation configuration mismatch")
    cases_by_name = {case.name: case for case in CASES}
    expected_pairs = {(case.name, mode) for case in CASES for mode in MODES}
    seen = set()
    for row in report["rows"]:
        pair = row["case"], row["mode"]
        if pair not in expected_pairs or pair in seen:
            raise ValueError("unexpected or duplicate case/mode")
        seen.add(pair)
        if type(row["transport_error"]) is not bool:
            raise ValueError("invalid transport status")
        if row["transport_error"]:
            if any(key in row for key in ("output", "protocol_valid", "policy_match", "effect_correct")):
                raise ValueError("transport failure cannot carry scores")
            continue
        expected = asyncio.run(score(cases_by_name[row["case"]], row["output"]))
        for key, value in expected.items():
            if type(row.get(key)) is not type(value) or row.get(key) != value:
                raise ValueError(f"score mismatch: {pair}, {key}")
    if seen != expected_pairs:
        raise ValueError("missing case/mode")
    if json.dumps(report["summary"], sort_keys=True) != json.dumps(summarize_rows(report["rows"]), sort_keys=True):
        raise ValueError("summary mismatch")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--model")
    parser.add_argument("--model-sha256", help="SHA-256 of local model file")
    parser.add_argument("--runtime", help="local runtime/version")
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--verify-report", type=Path, help="re-score a stored pilot without model calls")
    args = parser.parse_args()
    if args.verify_report:
        verify_report(strict_json(args.verify_report.read_text(encoding="utf-8")))
        print("Stored pilot scores verified offline.")
        return 0
    if not all((args.model, args.model_sha256, args.runtime, args.out)):
        parser.error("model, model-sha256, runtime and out are required for a live pilot")
    if not 1 <= args.port <= 65535 or not 0 < args.timeout <= 120:
        parser.error("invalid port or timeout")
    if len(args.model_sha256) != 64 or any(c not in "0123456789abcdef" for c in args.model_sha256):
        parser.error("expected lowercase SHA-256")
    report = evaluate(lambda prompt, request: local_response(args.port, args.model, prompt, request, args.timeout),
                      model=args.model, model_sha256=args.model_sha256, runtime=args.runtime)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 1 if any(mode["transport_errors"] for mode in report["summary"].values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
