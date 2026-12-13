"""Creative inspection (vision) and the schemas of the analyst's final write-up.

The analyst loop itself lives in analyst.py; these schemas are part of its reply format.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .data import DATASET_DIR
from .llm import LLMClient, MediaPart

# ---- creative analyst ---------------------------------------------------------------------------
class Moment(BaseModel):
    at: str = Field(description="Frame time as labelled (mm:ss.s)")
    shows: str = Field(description="What that frame shows, including any on-screen text")


class CreativeObservation(BaseModel):
    on_screen_text: list[str] = Field(description="Text visible on screen or in the image, verbatim")
    visual_description: str = Field(description="What the viewer sees, in one or two sentences")
    product_or_action_shown: str = Field(description="Product, app screen or action shown, or 'none'")
    moments: list[Moment] = Field(default_factory=list, description="Video only: one entry per labelled frame")


CREATIVE_SYSTEM = """You describe an ad creative precisely and briefly from the supplied images only.
Quote on-screen text verbatim. Do not guess at performance or at anything not visible. For a video
you get frames labelled with their time from the start of the original video: describe each frame
under its label in "moments"."""


def observe(llm: LLMClient, media_path: str, case_id: str, start_ms: int | None = None,
            end_ms: int | None = None) -> CreativeObservation | None:
    """Vision-model description of an ad image, or of labelled frames from a video (window)."""
    path = DATASET_DIR / media_path
    if not path.exists():
        return None
    part = MediaPart(path, start_ms / 1000 if start_ms is not None else None,
                     end_ms / 1000 if end_ms is not None else None)
    if part.is_video:
        span = (f"from {start_ms / 1000:g}s to {end_ms / 1000:g}s" if start_ms is not None else "across the whole video")
        text = f"Describe this video ad from frames taken {span}; each frame is labelled with its time."
    else:
        text = "Describe this ad image."
    return llm.generate("observe", CREATIVE_SYSTEM, [part, text], CreativeObservation, case_id=case_id)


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


class FundedOption(BaseModel):
    ad: str
    scope: str


class Composition(BaseModel):
    funded_options: list[FundedOption] = Field(
        description="Exactly the ad/scope pairs of the booked plan that your rationale recommends funding today")
    rationale: str = Field(description="Two to five sentences: the plan, why it fits the goal, budget and limit, "
                                       "and what would change it")
    analyzed: list[AnalyzedText] = Field(description="One entry per completed comparison in the fact sheet")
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
