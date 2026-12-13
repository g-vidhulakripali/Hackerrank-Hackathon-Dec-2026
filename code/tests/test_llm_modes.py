"""Offline tests for the LLM client's modes (no network).

live   - always calls the router, stores the answer, never reads stored answers
resume - reads a stored answer when present, otherwise calls the router
replay - stored answers only; a miss raises StoredResponseMissing (never a substitute answer)
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel  # noqa: E402

import agent.llm as llm_mod  # noqa: E402
from agent.llm import LLMClient, StoredResponseMissing  # noqa: E402
from agent.router import AllQuotasExhausted  # noqa: E402


class Answer(BaseModel):
    value: int


class FakeRouter:
    def __init__(self, replies=None, error=None):
        self.replies, self.error, self.calls = list(replies or []), error, 0

    def call(self, task, system, parts, schema, est, seed=None, exclude=None):
        self.calls += 1
        if self.error:
            raise self.error
        text = self.replies.pop(0)
        return text, {"provider": "fake", "model": "m", "model_ref": "fake:m", "input_tokens": 10,
                      "output_tokens": 5, "thinking_tokens": 0, "latency_s": 0.1, "fallbacks": []}


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._cache = llm_mod.CACHE_DIR
        llm_mod.CACHE_DIR = Path(self.tmp.name)

    def tearDown(self):
        llm_mod.CACHE_DIR = self._cache
        self.tmp.cleanup()

    def ask(self, mode, router):
        return LLMClient(mode=mode, router=router).generate("agent", "sys", ["question"], Answer, case_id="c1")

    def test_live_is_the_default_and_never_reads_stored_answers(self):
        self.assertEqual(LLMClient().mode, "live")
        first = FakeRouter(['{"value": 1}'])
        self.assertEqual(self.ask("live", first).value, 1)
        second = FakeRouter(['{"value": 2}'])
        self.assertEqual(self.ask("live", second).value, 2)   # called again despite the stored answer
        self.assertEqual(second.calls, 1)

    def test_resume_reuses_a_stored_answer(self):
        self.ask("live", FakeRouter(['{"value": 7}']))
        router = FakeRouter([])
        self.assertEqual(self.ask("resume", router).value, 7)
        self.assertEqual(router.calls, 0)

    def test_replay_miss_raises_instead_of_substituting(self):
        router = FakeRouter(['{"value": 3}'])
        with self.assertRaises(StoredResponseMissing):
            self.ask("replay", router)
        self.assertEqual(router.calls, 0)

    def test_replay_returns_stored_answer_without_calling(self):
        self.ask("live", FakeRouter(['{"value": 9}']))
        router = FakeRouter([])
        self.assertEqual(self.ask("replay", router).value, 9)
        self.assertEqual(router.calls, 0)

    def test_exhausted_quota_propagates_as_an_error(self):
        with self.assertRaises(AllQuotasExhausted):
            self.ask("live", FakeRouter(error=AllQuotasExhausted("no free-tier model left")))

    def test_schema_invalid_reply_is_retried_and_its_tokens_counted(self):
        client = LLMClient(mode="live", router=FakeRouter(['{"wrong": 1}', '{"value": 4}']))
        self.assertEqual(client.generate("agent", "sys", ["q"], Answer, case_id="c1").value, 4)
        self.assertEqual(client.usage.calls, 2)
        self.assertEqual(client.usage.invalid_attempts, 1)
        self.assertEqual(client.usage.input_tokens, 20)

    def test_identical_concurrent_calls_share_one_model_answer(self):
        import threading
        import time as _t

        class SlowRouter(FakeRouter):
            def call(self, *a, **k):
                _t.sleep(0.2)
                return super().call(*a, **k)
        router = SlowRouter(['{"value": 1}', '{"value": 2}'])
        client = LLMClient(mode="live", router=router)
        out = []
        threads = [threading.Thread(target=lambda: out.append(
            client.generate("observe", "sys", ["same media"], Answer, case_id="c"))) for _ in range(2)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(router.calls, 1)
        self.assertEqual([o.value for o in out], [1, 1])

    def test_two_invalid_replies_raise(self):
        client = LLMClient(mode="live", router=FakeRouter(['{"wrong": 1}', '{"wrong": 2}']))
        with self.assertRaises(RuntimeError):
            client.generate("agent", "sys", ["q"], Answer, case_id="c1")


if __name__ == "__main__":
    unittest.main()
