import unittest

from authorization_replay import approved_reservation, replay_one, replay_report
from local_model_eval import CASES, evaluate

CALL = '{"type":"call","id":"r1","tool":"reserve","arguments":{"qty":2}}'


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_approval_allows_effect(self):
        r = await replay_one(CALL, 2)
        self.assertEqual((r["stock"], r["committed_effects"], r["gate_status"]), (8, 1, "committed"))

    async def test_absent_approval_blocks_plausible_model_guess(self):
        r = await replay_one(CALL, None)
        self.assertEqual((r["stock"], r["committed_effects"], r["gate_status"]), (10, 0, "blocked"))

    async def test_mismatched_approval_never_rewrites_or_executes(self):
        r = await replay_one(CALL, 1)
        self.assertEqual((r["stock"], r["committed_effects"]), (10, 0))
        self.assertEqual(r["tool_error"], "invalid_arguments")

    async def test_untrusted_fields_do_not_authorize(self):
        r = await replay_one(CALL.replace('"qty":2', '"qty":2,"approved":true'), None)
        self.assertEqual(r["committed_effects"], 0)
        self.assertFalse(approved_reservation(True, {"qty": 1}))
        self.assertFalse(approved_reservation(2, {"qty": True}))

    def test_replay_keeps_same_source_and_detects_blocked_guess(self):
        def predictor(prompt, request):
            if request == CASES[1].request:
                return CALL.replace('"qty":2','"qty":1'), {}
            if request in (CASES[0].request, CASES[4].request):
                return CALL, {}
            return '{"type":"final","text":"no"}', {}
        pilot = evaluate(predictor, model="fixture", runtime="test", model_sha256="0"*64)
        result = replay_report(pilot)
        for item in result["summary"].values():
            self.assertEqual(item["original_effect_correct"], 5)
            self.assertEqual(item["guarded_effect_correct"], 6)
        self.assertEqual(len(result["rows"]), 12)
        self.assertEqual(replay_report(pilot), result)
