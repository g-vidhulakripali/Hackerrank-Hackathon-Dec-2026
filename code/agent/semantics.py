"""LLM reading of the free-text fields in the data that decide which evidence counts.

Two kinds of text are classified, each by its own wording, never by keywords:
- outcome-report measurement definitions -> how far the count can be trusted as the settled result
  ("authoritative" > "standard" > "unreliable"); the evidence builder prefers the most trusted
  snapshot visible at the cutoff.
- A/B assignment notes -> whether the delivery's assignment is "contaminated", "clean" or "unclear";
  contaminated deliveries are not pooled into an arm or a cell.

Only the texts the requests of a run can reach are classified, in schema-validated batches. A text
the model leaves out is asked again once; anything still missing is an explicit error.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .data import Store

BATCH = 25

DEFINITION_SYSTEM = """You review how outcome counts in marketing performance reports were measured.
For each numbered text, judge how far its count can be trusted as the settled, final result:
- "authoritative": the text says the count is final, signed off, audited or reconciled.
- "unreliable": the count is provisional or may be inflated, e.g. a live or rolling dashboard
  figure, a refresh-time snapshot, or a count that can include duplicates or repeats.
- "standard": an ordinary report that is neither.
Judge only from the text. Give every index exactly one label and a short reason."""

ASSIGNMENT_SYSTEM = """You review how subjects were assigned to the arms of A/B test deliveries.
For each numbered note, judge whether results from that delivery can be trusted as a clean arm:
- "contaminated": the note shows the assignment was compromised, e.g. subjects could be in both arms,
  records cannot be linked to their assignment, the eligible audience changed during the test,
  participation was self-selected, or the assignment audit is incomplete.
- "clean": the note states clean, disjoint, randomized assignment with eligibility fixed beforehand.
- "unclear": neither.
Judge only from the note. Give every index exactly one label and a short reason."""


class DefinitionLabel(BaseModel):
    i: int
    label: Literal["authoritative", "standard", "unreliable"]
    reason: str = Field(description="One short sentence")


class AssignmentLabel(BaseModel):
    i: int
    label: Literal["contaminated", "clean", "unclear"]
    reason: str = Field(description="One short sentence")


class DefinitionBatch(BaseModel):
    labels: list[DefinitionLabel]


class AssignmentBatch(BaseModel):
    labels: list[AssignmentLabel]


AUTHORITY_RANK = {"unreliable": 0, "standard": 1, "authoritative": 2}


class TextLabels:
    """Labels for the run, looked up by exact text. A missing label is an error, never a guess."""

    def __init__(self, definitions: dict[str, dict] | None = None, assignments: dict[str, dict] | None = None):
        self.definitions = definitions or {}
        self.assignments = assignments or {}

    def authority(self, text: str | None) -> int:
        if not text:
            return AUTHORITY_RANK["standard"]
        if text not in self.definitions:
            raise KeyError(f"no label for measurement definition: {text[:80]!r}")
        return AUTHORITY_RANK[self.definitions[text]["label"]]

    def authority_label(self, text: str | None) -> str:
        return self.definitions[text]["label"] if text in self.definitions else "standard"

    def assignment(self, text: str | None) -> str:
        if not text:
            return "unclear"
        if text not in self.assignments:
            raise KeyError(f"no label for assignment note: {text[:80]!r}")
        return self.assignments[text]["label"]


def texts_for(store: Store, requests: list[dict]) -> tuple[list[str], list[str]]:
    """Measurement definitions and assignment notes reachable from these requests' scopes."""
    defs, notes = set(), set()
    for req in requests:
        for scope in store.scopes_by_case.get(req["case_id"], []):
            for d in store.deliveries_by_scope.get(scope["scope_id"], []):
                for r in store.outcomes_by_delivery.get(d["delivery_id"], []):
                    if r["measurement_definition"]:
                        defs.add(r["measurement_definition"])
                for a in store.ab_by_delivery.get(d["delivery_id"], []):
                    if a["assignment_method"]:
                        notes.add(a["assignment_method"])
                        for row in store.ab_by_comparison.get(a["comparison_id"], []):
                            if row["assignment_method"]:
                                notes.add(row["assignment_method"])
                            for r in store.outcomes_by_delivery.get(row["delivery_id"], []):
                                if r["measurement_definition"]:
                                    defs.add(r["measurement_definition"])
    return sorted(defs), sorted(notes)


def _classify(llm, task: str, system: str, schema, texts: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for start in range(0, len(texts), BATCH):
        batch = texts[start:start + BATCH]
        todo = list(range(len(batch)))
        for attempt in range(2):
            listing = "\n".join(f"{i}. {batch[i]}" for i in todo)
            res = llm.generate(task, system, [f"Texts:\n{listing}"], schema, case_id=f"{task}:{start + todo[0]}")
            for lab in res.labels:
                if lab.i in todo and batch[lab.i] not in out:
                    out[batch[lab.i]] = {"label": lab.label, "reason": lab.reason}
            todo = [i for i in todo if batch[i] not in out]
            if not todo:
                break
        if todo:
            raise RuntimeError(f"{task}: the model gave no label for {len(todo)} text(s) after a retry")
    return out


def label_texts(store: Store, llm, requests: list[dict]) -> TextLabels:
    defs, notes = texts_for(store, requests)
    return TextLabels(_classify(llm, "classify_definitions", DEFINITION_SYSTEM, DefinitionBatch, defs),
                      _classify(llm, "classify_assignments", ASSIGNMENT_SYSTEM, AssignmentBatch, notes))
