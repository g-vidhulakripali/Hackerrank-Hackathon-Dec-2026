"""Creative inspection (vision) and the schemas of the analyst's final write-up.

The analyst loop itself lives in analyst.py; these schemas are part of its reply format.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .data import DATASET_DIR
from .llm import LLMClient, MediaPart

# ---- creative analyst ---------------------------------------------------------------------------
class CreativeObservation(BaseModel):
    on_screen_text: list[str] = Field(description="Text visible on screen or in the image, verbatim")
    visual_description: str = Field(description="What the viewer sees, in one or two sentences")
    product_or_action_shown: str = Field(description="Product, app screen or action shown, or 'none'")


CREATIVE_SYSTEM = """You describe an ad creative precisely and briefly. Report only what is visible or
audible in the supplied media. Quote on-screen text verbatim. Do not guess at performance."""


def observe(llm: LLMClient, media_path: str, case_id: str, start_ms: int | None = None,
            end_ms: int | None = None) -> CreativeObservation | None:
    path = DATASET_DIR / media_path
    if not path.exists():
        return None
    part = MediaPart(path, start_ms / 1000 if start_ms is not None else None,
                     end_ms / 1000 if end_ms is not None else None)
    window = (f" The images are keyframes from {start_ms / 1000:g}s to {end_ms / 1000:g}s of the video."
              if start_ms is not None else " The image is the ad's still.")
    return llm.generate("observe", CREATIVE_SYSTEM, [part, f"Describe this creative.{window}"],
                        CreativeObservation, case_id=case_id)


# ---- final write-up schemas ------------------------------------------------------------------------------
class CreativeRec(BaseModel):
    ad_variant_id: str | None
    element: str
    reference: str = Field(description="Timestamp window, image detail or exact line of copy")
    proposed_change: str
    reason: str
    source_id: str = Field(description="ID from the fact sheet that supports the reference")


class ProposedTest(BaseModel):
    arms: list[str]
    varied: list[str]
    held_fixed: list[str]
    decision_rule: str


class AnalyzedText(BaseModel):
    comparison_id: str
    varied: list[str]
    held_fixed: list[str]
    finding: str


class Composition(BaseModel):
    rationale: str = Field(description="Two to four sentences: the plan, why it fits the goal, budget and limit")
    analyzed: list[AnalyzedText]
    proposed_tests: list[ProposedTest]
    creative: list[CreativeRec]


def _compact(x):
    """Drop nulls, empty containers and false flags to keep the prompt small."""
    if isinstance(x, dict):
        out = {k: _compact(v) for k, v in x.items()}
        return {k: v for k, v in out.items() if v not in (None, [], {}, "", False)}
    if isinstance(x, list):
        return [_compact(v) for v in x]
    return x
