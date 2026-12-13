"""Test doubles: a scripted LLM (no network) and helpers to load real dataset cases."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.data import DATASET_DIR, Store, read_requests  # noqa: E402
from agent.semantics import TextLabels, texts_for  # noqa: E402


class ScriptedLLM:
    """Returns scripted replies per task, in order. Classification tasks label every text the same way.

    `script` maps a task name to a list of replies (dicts validated against the requested schema) or
    exceptions to raise. Every call is recorded in `calls` as (task, parts)."""

    mode = "live"

    def __init__(self, script: dict | None = None, definition_label="standard", assignment_label="unclear"):
        self.script = {k: list(v) for k, v in (script or {}).items()}
        self.calls: list[tuple[str, list]] = []
        self.labels = {"classify_definitions": definition_label, "classify_assignments": assignment_label}

    def generate(self, task, system, parts, schema, case_id=None):
        self.calls.append((task, parts))
        if task in self.labels:
            idx = [int(m) for m in re.findall(r"^(\d+)\. ", parts[0], re.M)]
            return schema.model_validate({"labels": [{"i": i, "label": self.labels[task], "reason": "test"} for i in idx]})
        queue = self.script.get(task)
        if not queue:
            raise AssertionError(f"unexpected LLM call for task {task!r}")
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return schema.model_validate(reply)

    def count(self, task: str) -> int:
        return sum(1 for t, _ in self.calls if t == task)


_STORE = None
_REQS = None


def store_and_requests(definition_label="standard", assignment_label="unclear"):
    """Real dataset, with every text labelled uniformly (tests that need other labels set their own)."""
    global _STORE, _REQS
    if _STORE is None:
        _STORE = Store()
        _REQS = {r["case_id"]: r for r in read_requests(DATASET_DIR / "marketing_requests.csv")}
    d, n = texts_for(_STORE, list(_REQS.values()))
    _STORE.labels = TextLabels({t: {"label": definition_label, "reason": "test"} for t in d},
                               {t: {"label": assignment_label, "reason": "test"} for t in n})
    return _STORE, _REQS


def composition(funded, rationale="Plan as booked.", analyzed=(), proposed=(), creative=()):
    return {"funded_options": [{"ad": a, "scope": s} for a, s in funded], "rationale": rationale,
            "analyzed": list(analyzed), "proposed_tests": list(proposed), "creative": list(creative)}


def step(notes="", constraints=None, tools=(), final=None):
    return {"notes": notes, "plan_constraints": constraints, "tool_calls": list(tools), "final": final}
