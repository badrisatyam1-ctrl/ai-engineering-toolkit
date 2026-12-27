"""Regression tests for the simulator's JSON and callback trust boundaries."""
import unittest

from agentlab import Agent, FINAL, Policy, ScriptedModel, Tool, TransientError, call


class BoundaryTests(unittest.IsolatedAsyncioTestCase):
    def test_policy_rejects_nonfinite_and_noninteger_limits(self):
        bad = (
            {"model_timeout": float("nan")}, {"tool_timeout": float("inf")},
            {"retry_delay": float("nan")}, {"max_attempts": 1.5},
            {"max_turns": True}, {"tool_timeout": True},
        )
        for kwargs in bad:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Policy(**kwargs)

    async def test_non_string_json_key_cannot_alias_string_key(self):
        invoked = []
        async def handler(args, key):
            invoked.append(args)
            return {"ok": True}
        agent = Agent({"reserve": Tool(handler, lambda _: True)})
        action = call()
        action["arguments"] = {"nested": {1: "value"}}
        result = await agent.run(ScriptedModel([action, FINAL]))
        self.assertEqual(result.status, "protocol_error")
        self.assertEqual(invoked, [])

    async def test_tuple_is_not_json_array(self):
        action = call()
        action["arguments"] = {"nested": (1, 2)}
        result = await Agent({}).run(ScriptedModel([action, FINAL]))
        self.assertEqual(result.status, "protocol_error")

    async def test_non_json_tool_value_rejected(self):
        async def handler(args, key):
            return {"nested": {1: "value"}}
        result = await Agent({"reserve": Tool(handler, lambda _: True)}).run(
            ScriptedModel([call(), FINAL]))
        self.assertEqual(result.tool_results[0].get("error"), "invalid_tool_result")

    async def test_validator_exception_is_redacted_and_not_retried(self):
        async def handler(args, key):
            self.fail("handler must not run")
        def broken(args):
            raise RuntimeError("secret-like-validator-error")
        result = await Agent({"reserve": Tool(handler, broken)}).run(
            ScriptedModel([call(), FINAL]))
        self.assertEqual(result.tool_results[0]["error"], "validation_error")
        self.assertNotIn("secret-like", str(result.report()))

    async def test_retries_keep_original_arguments(self):
        seen = []
        async def handler(args, key):
            seen.append((args["qty"], key))
            if len(seen) == 1:
                args["qty"] = 99
                raise TransientError("transient")
            return {"remaining": 8}
        result = await Agent({"reserve": Tool(handler, lambda _: True, True)}).run(
            ScriptedModel([call(), FINAL]))
        self.assertEqual(result.status, "completed")
        self.assertEqual([qty for qty, _ in seen], [2, 2])
        self.assertEqual(seen[0][1], seen[1][1])

    async def test_validator_mutation_does_not_change_handler_input(self):
        seen = []
        def validator(args):
            args["qty"] = 99
            return True
        async def handler(args, key):
            seen.append(args["qty"])
            return {"remaining": 8}
        await Agent({"reserve": Tool(handler, validator)}).run(
            ScriptedModel([call(), FINAL]))
        self.assertEqual(seen, [2])

    async def test_model_cannot_poison_cached_nested_tool_result(self):
        async def handler(args, key):
            return {"nested": {"remaining": 8}}
        class MutatingModel(ScriptedModel):
            async def next(self, observations):
                if observations:
                    observations[0]["value"]["nested"]["remaining"] = -999
                return await super().next(observations)
        result = await Agent({"reserve": Tool(handler, lambda _: True)}).run(
            MutatingModel([call(), call(), FINAL]))
        self.assertEqual([x["value"]["nested"]["remaining"] for x in result.tool_results], [8, 8])

    async def test_lone_unicode_surrogate_is_stable_and_redacted(self):
        # JSON escaping must not expose the identifier or crash key hashing.
        action = call(call_id="private-\ud800")
        async def handler(args, key):
            return {"remaining": 8}
        result = await Agent({"reserve": Tool(handler, lambda _: True)}).run(
            ScriptedModel([action, FINAL]))
        self.assertEqual(result.status, "completed")
        self.assertNotIn("private-", str(result.report()))

    async def test_validator_must_return_boolean_true(self):
        async def handler(args, key):
            self.fail("unexpected handler invocation")
        result = await Agent({"reserve": Tool(handler, lambda _: "false")}).run(
            ScriptedModel([call(), FINAL]))
        self.assertEqual(result.tool_results[0]["error"], "invalid_arguments")

    async def test_returned_tool_payload_is_detached(self):
        payload = {"nested": {"remaining": 8}}
        async def handler(args, key):
            return payload
        result = await Agent({"reserve": Tool(handler, lambda _: True)}).run(
            ScriptedModel([call(), FINAL]))
        payload["nested"]["remaining"] = 99
        self.assertEqual(result.tool_results[0]["value"]["nested"]["remaining"], 8)
