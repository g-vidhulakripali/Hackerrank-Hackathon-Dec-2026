"""Live capability tests for every configured free-tier model (makes real API calls).

For each model the router resolves from the available keys:
  structured  - returns JSON that validates against the agent's AgentStep schema
  reasoning   - picks the only fundable option (cheapest fails the limit, another is pending)
  tool_choice - with the analyst prompt and a lift-attribution question, asks for get_ab_test
  vision      - (image models) reads on-screen text from a dataset video frame
Plus a live fallback test: a route whose first model does not exist must fall back to a working one.
Calls are recorded in the router's quota ledger. Writes code/tests/live_providers_report.json.

Usage: .venv/Scripts/python code/tests/live_providers.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel  # noqa: E402

from agent.analyst import SYSTEM as ANALYST_SYSTEM, AgentStep  # noqa: E402
from agent.data import DATASET_DIR  # noqa: E402
from agent.llm import LLMClient, MediaPart  # noqa: E402
from agent.providers import ProviderError, extract_json  # noqa: E402

FACTS = {"request": {"question": "Which ad should get the $100, and why?", "objective": "cost_per_outcome",
                     "secondary_metric": "return_rate", "secondary_operator": "<=", "secondary_limit_pct": 10,
                     "as_of": "2026-06-05", "budget_usd": 100},
         "candidates": [
             {"ad": "A", "cost_per_outcome": 4.0, "secondary_rate_pct": 12.0, "secondary_status": "confirmed"},
             {"ad": "B", "cost_per_outcome": 5.0, "secondary_rate_pct": 6.0, "secondary_status": "confirmed"},
             {"ad": "C", "cost_per_outcome": 3.5, "secondary_status": "pending", "secondary_expected": "2026-06-09"}]}


class Pick(BaseModel):
    fund: str
    reason: str


class Seen(BaseModel):
    on_screen_text: list[str]


def call(router, ref, system, parts, schema, max_tokens=1200):
    provider = ref.split(":")[0]
    t0 = time.time()
    res = router.adapters[provider].generate(router.models[ref]["id"], system, parts,
                                              schema.model_json_schema(), max_tokens, 20261212)
    with router.lock:
        router._record(provider, ref, res.input_tokens + res.output_tokens)
    return res, round(time.time() - t0, 1)


def main():
    llm = LLMClient(mode="replay")
    router = llm.router
    frame = MediaPart(DATASET_DIR / "media/starbucks/scheduled-pickup-1094349916323568.mp4", 3.2, 3.9).images()[:1]
    report = {"resolved": {k: v["id"] for k, v in router.models.items()}, "notes": router.resolve_notes, "models": {}}
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for ref in sorted(router.models):
        if only and not any(o in ref for o in only):
            continue
        m = router.models[ref]
        r = report["models"][ref] = {"model": m["id"], "tests": {}}
        tests = {
            "structured": (ANALYST_SYSTEM, ["Fact sheet (JSON):\n" + json.dumps(FACTS),
                                            "Round 1 of 3: call tools for missing evidence, or finish if you have enough."], AgentStep),
            "reasoning": ("You are a marketing analyst. Reply with JSON only.",
                          ["Options (JSON): " + json.dumps(FACTS) + "\nThe secondary limit is a hard constraint and pending "
                           "results cannot be used. Which ad should be funded? Answer with its letter in 'fund'."], Pick),
            "tool_choice": (ANALYST_SYSTEM, ["Fact sheet (JSON):\n" + json.dumps({
                "request": {"question": "The account team credits the new opening line for the lift in confirmed claims. "
                                        "What can we claim?", "objective": "cost_per_outcome"},
                "available_tools_hint": {"completed_comparisons": ["ab-test_41"]}}),
                "Round 1 of 3: call tools for missing evidence, or finish if you have enough."], AgentStep),
        }
        if "image" in m["caps"]:
            tests["vision"] = ("Read the ad frame. Reply with JSON only.",
                               frame + ["List the text visible on screen, verbatim, in on_screen_text."], Seen)
        for name, (system, parts, schema) in tests.items():
            try:
                res, secs = call(router, ref, system, parts, schema)
                obj = schema.model_validate_json(extract_json(res.text))
                ok = True
                if name == "reasoning":
                    ok = obj.fund.strip().upper().startswith("B")
                elif name == "tool_choice":
                    ok = any(c.name == "get_ab_test" for c in obj.tool_calls)
                elif name == "vision":
                    ok = any("order ahead" in t.lower() for t in obj.on_screen_text)
                r["tests"][name] = {"pass": ok, "seconds": secs, "in": res.input_tokens, "out": res.output_tokens,
                                    "answer": (obj.model_dump_json()[:160])}
                if res.headers:
                    r["rate_headers"] = {k: v for k, v in res.headers.items() if "ratelimit" in k or k == "retry-after"}
            except ProviderError as exc:
                r["tests"][name] = {"pass": False, "error": f"{exc.kind}: {str(exc)[:160]}"}
            except Exception as exc:  # invalid JSON or schema mismatch
                r["tests"][name] = {"pass": False, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
        print(ref, {k: ("PASS" if v.get("pass") else "FAIL") for k, v in r["tests"].items()})

    # Live fallback: first model in the route does not exist.
    working = next((ref for ref in ("nvidia:glm-flash", "gemini:flash-lite-3.1") if ref in router.models), None)
    if working:
        router.models["nvidia:does-not-exist"] = {"id": "nvidia/does-not-exist-model", "caps": {"text"}, "quality": 3, "limits": {}}
        router.cfg["routes"]["fallback_test"] = {"needs": ["text"], "min_quality": 1, "max_output_tokens": 200,
                                                 "order": ["nvidia:does-not-exist", working]}
        try:
            text, meta = router.call("fallback_test", "Reply with JSON only.", ['Return {"fund": "B", "reason": "test"}.'],
                                     Pick.model_json_schema(), 50)
            report["fallback"] = {"pass": meta["model_ref"] == working and meta["fallbacks"] == ["nvidia:does-not-exist"],
                                  "used": meta["model_ref"], "skipped": meta["fallbacks"]}
        except Exception as exc:
            report["fallback"] = {"pass": False, "error": str(exc)[:200]}
        print("fallback", report["fallback"])
    out = Path(__file__).with_name("live_providers_report_new.json" if only else "live_providers_report.json")
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
