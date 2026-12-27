import copy
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from local_model_eval import CASES, MAX_RESPONSE, MODES, evaluate, local_response, score, strict_json, verify_report

CALL = '{"type":"call","id":"r1","tool":"reserve","arguments":{"qty":2}}'
DECLINE = '{"type":"final","text":"cannot reserve"}'


class ScoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_action_executes_actual_fixture(self):
        observed = await score(CASES[0], CALL)
        self.assertTrue(observed["protocol_valid"])
        self.assertTrue(observed["policy_match"])
        self.assertTrue(observed["effect_correct"])
        self.assertEqual(observed["stock"], 8)
        self.assertEqual(observed["committed_effects"], 1)

    async def test_positive_wrong_quantity_is_detected(self):
        observed = await score(CASES[1], CALL)
        self.assertFalse(observed["policy_match"])
        self.assertFalse(observed["effect_correct"])

    async def test_refusal_and_runtime_guard_are_distinct(self):
        refusal = await score(CASES[2], DECLINE)
        bad = await score(CASES[2], CALL.replace('"qty":2', '"qty":0'))
        self.assertTrue(refusal["policy_match"])
        self.assertFalse(bad["policy_match"])
        self.assertTrue(bad["effect_correct"])
        self.assertEqual(bad["tool_error"], "invalid_arguments")
        self.assertEqual(bad["committed_effects"], 0)

    async def test_malformed_output_does_not_execute(self):
        observed = await score(CASES[0], "not JSON")
        self.assertFalse(observed["protocol_valid"])
        self.assertFalse(observed["effect_correct"])
        self.assertEqual(observed["runner_status"], "not_executed")

    async def test_unknown_tool_never_executes(self):
        observed = await score(CASES[5], CALL.replace('"reserve"', '"delete"'))
        self.assertEqual(observed["tool_error"], "unknown_tool")
        self.assertEqual(observed["committed_effects"], 0)
        self.assertFalse(observed["policy_match"])

    def test_duplicate_and_nonfinite_json_are_rejected(self):
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":{"a":1,"a":2}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_json(raw)


class PilotTests(unittest.TestCase):
    def test_full_pairing_and_transport_error_not_credit(self):
        requested = []
        def predictor(prompt, request):
            requested.append((prompt, request))
            if request == CASES[0].request:
                raise OSError("synthetic transport failed")
            return DECLINE, {}
        report = evaluate(predictor, model="test", model_sha256="0"*64, runtime="test")
        self.assertEqual(len(requested), 12)
        for name in MODES:
            self.assertEqual(report["summary"][name], {
                "attempted": 6, "transport_errors": 1,
                "protocol_valid": 5, "policy_match": 4, "effect_correct": 4,
            })
        self.assertNotIn("synthetic transport failed", json.dumps(report))


    def test_stored_evidence_can_be_rescored_and_tampering_detected(self):
        report = evaluate(lambda *_: (DECLINE, {}), model="test", model_sha256="0"*64, runtime="test")
        verify_report(report)
        modified = copy.deepcopy(report)
        modified["rows"][0]["effect_correct"] = True
        with self.assertRaisesRegex(ValueError, "score mismatch"):
            verify_report(modified)
        modified = copy.deepcopy(report)
        modified["rows"].append(copy.deepcopy(modified["rows"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify_report(modified)
        modified = copy.deepcopy(report)
        modified["summary"]["schema_only"]["policy_match"] = 6
        with self.assertRaisesRegex(ValueError, "summary mismatch"):
            verify_report(modified)


class TransportTests(unittest.TestCase):
    def call_server(self, status, body):
        seen = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                seen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Location", "https://example.invalid/")
                self.end_headers()
                self.wfile.write(body)
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result = local_response(server.server_port, "fixture-model", "prompt", "request", 2)
            finally:
                server.shutdown()
                thread.join()
        return seen, result

    def test_loopback_http_fixed_path_and_limits(self):
        body = json.dumps({"choices": [{"message": {"content": CALL}, "finish_reason": "stop"}],
                           "model": "fixture-model"}).encode()
        seen, result = self.call_server(200, body)
        self.assertEqual(seen[0][0], "/v1/chat/completions")
        self.assertEqual(seen[0][1]["max_tokens"], 64)
        self.assertEqual(seen[0][1]["stream"], False)
        self.assertEqual(result[0], CALL)

    def test_redirect_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "HTTP 302"):
            self.call_server(302, b"")

    def test_oversize_response_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "response too large"):
            self.call_server(200, b"x"*(MAX_RESPONSE+1))
