"""Offline tests for the quota-aware router (no network).

Run: .venv/Scripts/python -m unittest discover -s code/tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.providers import ProviderError, Result  # noqa: E402
from agent.router import AllQuotasExhausted, Router  # noqa: E402


class FakeAdapter:
    def __init__(self, models, fail=None):
        self.models, self.fail, self.calls = models, fail or {}, []

    def list_models(self):
        return [{"id": m, "free": True, "inputs": ["text", "image"]} for m in self.models]

    def generate(self, model, system, parts, schema, max_tokens, seed):
        self.calls.append(model)
        if model in self.fail:
            raise self.fail[model]
        return Result(text='{"ok": true}', input_tokens=100, output_tokens=50, model_version=model)


def config(rpd=3, tpd=None):
    return {"safety_margin": 1.0, "providers": {
        "a": {"enabled": True, "kind": "fake", "reset_timezone": "UTC", "limits": {},
              "models": {"big": {"match": "^big$", "caps": ["text"], "quality": 3, "limits": {"rpd": rpd, "tpd": tpd}},
                         "eye": {"match": "^eye$", "caps": ["text", "image"], "quality": 2, "limits": {}}}},
        "b": {"enabled": True, "kind": "fake", "reset_timezone": "UTC", "limits": {"rpd": 100},
              "models": {"mid": {"match": "^mid", "caps": ["text"], "quality": 2, "limits": {}}}}},
        "routes": {"compose": {"needs": ["text"], "min_quality": 2, "max_output_tokens": 100,
                               "order": ["a:big", "b:mid", "a:eye"]},
                   "observe": {"needs": ["image"], "min_quality": 2, "max_output_tokens": 100, "order": ["a:eye"]}}}


class RouterTests(unittest.TestCase):
    def make(self, cfg, adapters):
        self.tmp = tempfile.TemporaryDirectory()
        r = Router(cfg, Path(self.tmp.name), adapters=adapters)
        r.resolve()
        return r

    def tearDown(self):
        self.tmp.cleanup()

    def test_prefers_route_order_then_falls_back_on_daily_limit(self):
        a, b = FakeAdapter(["big", "eye"]), FakeAdapter(["mid-v2"])
        r = self.make(config(rpd=2), {"a": a, "b": b})
        used = [r.call("compose", "s", ["x"], {}, 10)[1]["model_ref"] for _ in range(4)]
        self.assertEqual(used, ["a:big", "a:big", "b:mid", "b:mid"])

    def test_vision_task_only_uses_image_models(self):
        r = self.make(config(), {"a": FakeAdapter(["big", "eye"]), "b": FakeAdapter(["mid"])})
        self.assertEqual(r.candidates("observe"), ["a:eye"])

    def test_quota_error_marks_model_exhausted_and_falls_back(self):
        a = FakeAdapter(["big", "eye"], fail={"big": ProviderError("quota_day", "per day limit")})
        r = self.make(config(rpd=50), {"a": a, "b": FakeAdapter(["mid"])})
        meta = r.call("compose", "s", ["x"], {}, 10)[1]
        self.assertEqual(meta["model_ref"], "b:mid")
        self.assertEqual(meta["fallbacks"], ["a:big"])
        self.assertIn("a:big", r.state["exhausted"])
        self.assertEqual(r.call("compose", "s", ["x"], {}, 10)[1]["model_ref"], "b:mid")

    def test_auth_error_disables_provider(self):
        a = FakeAdapter(["big", "eye"], fail={"big": ProviderError("auth", "bad key")})
        r = self.make(config(), {"a": a, "b": FakeAdapter(["mid"])})
        r.call("compose", "s", ["x"], {}, 10)
        self.assertIn("a", r.state["disabled"])
        self.assertNotIn("a:eye", r.candidates("compose"))

    def test_raises_when_everything_is_exhausted(self):
        a = FakeAdapter(["big", "eye"])
        cfg = config(rpd=1)
        cfg["routes"]["compose"]["order"] = ["a:big"]
        r = self.make(cfg, {"a": a})
        r.call("compose", "s", ["x"], {}, 10)
        with self.assertRaises(AllQuotasExhausted):
            r.call("compose", "s", ["x"], {}, 10)

    def test_usage_persists_across_restarts(self):
        a = FakeAdapter(["big", "eye"])
        cfg = config(rpd=2)
        cfg["routes"]["compose"]["order"] = ["a:big"]
        r = self.make(cfg, {"a": a})
        r.call("compose", "s", ["x"], {}, 10)
        r2 = Router(cfg, Path(self.tmp.name), adapters={"a": a})
        r2.resolve()
        r2.call("compose", "s", ["x"], {}, 10)
        with self.assertRaises(AllQuotasExhausted):
            r2.call("compose", "s", ["x"], {}, 10)

    def test_token_day_limit(self):
        a = FakeAdapter(["big", "eye"])
        cfg = config(rpd=100, tpd=500)
        cfg["routes"]["compose"]["order"] = ["a:big", "b:mid"]
        r = self.make(cfg, {"a": a, "b": FakeAdapter(["mid"])})
        refs = [r.call("compose", "s", ["x"], {}, 10)[1]["model_ref"] for _ in range(4)]
        self.assertEqual(refs[:2], ["a:big", "a:big"])   # 2 x (150 used + 110 estimate) fits 500
        self.assertEqual(refs[-1], "b:mid")


class KeyChangeTests(RouterTests):
    def test_new_key_resets_that_providers_saved_usage_only(self):
        import os
        cfg = config(rpd=1)
        cfg["routes"]["compose"]["order"] = ["a:big"]
        cfg["providers"]["a"]["api_key_env"] = "FAKE_A_KEY"
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["FAKE_A_KEY"] = "first"
        try:
            r = Router(cfg, Path(self.tmp.name), adapters={"a": FakeAdapter(["big", "eye"])})
            r._forget_if_key_changed("a", "first")
            r.resolve()
            r.call("compose", "s", ["x"], {}, 10)
            r._save()
            same = Router(cfg, Path(self.tmp.name), adapters={"a": FakeAdapter(["big", "eye"])})
            same._forget_if_key_changed("a", "first")
            same.resolve()
            with self.assertRaises(AllQuotasExhausted):      # same key: yesterday's usage still counts
                same.call("compose", "s", ["x"], {}, 10)
            new = Router(cfg, Path(self.tmp.name), adapters={"a": FakeAdapter(["big", "eye"])})
            new._forget_if_key_changed("a", "second")
            new.resolve()
            self.assertEqual(new.call("compose", "s", ["x"], {}, 10)[1]["model_ref"], "a:big")
            self.assertNotIn("second", json.dumps(new.state))   # only a fingerprint is stored
        finally:
            os.environ.pop("FAKE_A_KEY", None)


class CooldownTests(RouterTests):
    def test_waits_for_paused_model_instead_of_giving_up(self):
        clock = [1000.0]
        cfg = config(rpd=100)
        cfg["routes"]["compose"]["order"] = ["a:big"]
        a = FakeAdapter(["big", "eye"])
        self.tmp = tempfile.TemporaryDirectory()
        r = Router(cfg, Path(self.tmp.name), adapters={"a": a}, clock=lambda: clock[0],
                   sleep=lambda s: clock.__setitem__(0, clock[0] + s + 1))
        r.resolve()
        calls = {"n": 0}
        real = a.generate

        def flaky(*args):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ProviderError("rate_minute", "429", retry_after=0.01)
            return real(*args)
        a.generate = flaky
        meta = r.call("compose", "s", ["x"], {}, 10)[1]
        self.assertEqual(meta["model_ref"], "a:big")


class BoundedRetryTests(unittest.TestCase):
    """A persistent provider fault must end in an explicit error, never an endless retry loop."""

    def tearDown(self):
        self.tmp.cleanup()

    def _router(self, fail_kind):
        clock = [1000.0]
        cfg = config(rpd=10_000)
        err = ProviderError(fail_kind, "always failing")
        a = FakeAdapter(["big", "eye"], fail={"big": err, "eye": err})
        b = FakeAdapter(["mid"], fail={"mid": err})
        self.tmp = tempfile.TemporaryDirectory()
        r = Router(cfg, Path(self.tmp.name), adapters={"a": a, "b": b}, clock=lambda: clock[0],
                   sleep=lambda s: clock.__setitem__(0, clock[0] + s))
        r.resolve()
        return r, a, b

    def test_persistent_server_errors_raise_provider_unavailable(self):
        from agent.router import MIN_ERRORS, ProviderUnavailable
        r, a, b = self._router("server")
        with self.assertRaises(ProviderUnavailable) as ctx:
            r.call("compose", "s", ["x"], {}, 10)
        self.assertIn("provider errors", str(ctx.exception))
        self.assertEqual(len(a.calls) + len(b.calls), max(MIN_ERRORS, 3 * 3))

    def test_persistent_bad_requests_also_stop(self):
        from agent.router import ProviderUnavailable
        r, _, _ = self._router("bad_request")
        with self.assertRaises(ProviderUnavailable):
            r.call("compose", "s", ["x"], {}, 10)

    def test_endless_rate_limits_hit_the_call_deadline(self):
        from agent.router import ProviderUnavailable
        clock = [1000.0]
        cfg = config(rpd=10_000)
        cfg["routes"]["compose"]["order"] = ["a:big"]
        a = FakeAdapter(["big", "eye"], fail={"big": ProviderError("rate_minute", "429", retry_after=60)})
        self.tmp = tempfile.TemporaryDirectory()
        r = Router(cfg, Path(self.tmp.name), adapters={"a": a}, clock=lambda: clock[0],
                   sleep=lambda s: clock.__setitem__(0, clock[0] + s))
        r.resolve()
        with self.assertRaises(ProviderUnavailable):
            r.call("compose", "s", ["x"], {}, 10)


if __name__ == "__main__":
    unittest.main()
