"""Gemini-backed steps: question interpretation, creative inspection and plan wording.

Each step has a schema, a fixed prompt (versioned through config prompt_version) and a
deterministic fallback, so the pipeline still produces a complete row offline.
"""
from __future__ import annotations

import json
import mimetypes

from pydantic import BaseModel, Field

from .data import DATASET_DIR
from .llm import GeminiClient, MediaPart
from .spec import RequestSpec, extract_rules, numbers_in_question

# ---- interpreter --------------------------------------------------------------------------------
INTERPRETER_SYSTEM = """You read one marketing budget request and extract what it asks for.
Return JSON matching the schema. Rules:
- List every distinct ask as a short imperative phrase.
- Copy numbers exactly as written in the question. Never infer or compute a number.
- For shared caps, keep only the cap value published and effective on or before the cutoff date given.
- Leave a field empty or null when the question does not state it."""


def interpret(llm: GeminiClient, req: dict) -> tuple[RequestSpec, list[str]]:
    """Rule extraction merged with the model's reading. Returns (spec, notes)."""
    rules = extract_rules(req)
    notes = []
    prompt = (f"Cutoff date (as_of): {req['as_of']}\nDecision deadline: {req['decision_deadline']}\n"
              f"Budget USD: {req['budget_usd']}\nObjective: {req['objective']}\n"
              f"Success event: {req['success_event']}\nSecondary limit: {req['secondary_metric']} "
              f"{req['secondary_operator']} {req['secondary_limit_pct']}\n\nQuestion:\n{req['question']}")
    model = llm.generate("interpret", INTERPRETER_SYSTEM, [prompt], RequestSpec, case_id=req["case_id"])
    if model is None:
        notes.append("interpreter: offline, rule extraction only")
        return rules, notes
    bad = numbers_in_question(model, req)
    if bad:
        notes.append(f"interpreter: dropped numbers not in the question: {bad}")
    spec = RequestSpec(
        asks=model.asks,
        wants_creative=model.wants_creative or rules.wants_creative,
        wants_test=model.wants_test or rules.wants_test,
        wants_peer=model.wants_peer or rules.wants_peer,
        wants_booking_order=model.wants_booking_order or rules.wants_booking_order,
        stress_extra_failures=model.stress_extra_failures or rules.stress_extra_failures,
        # Numeric constraints: rule extraction wins; model values are used only if verified verbatim.
        min_outcomes=rules.min_outcomes if rules.min_outcomes is not None else
        (model.min_outcomes if f"{model.min_outcomes}" not in bad else None),
        unit_values=rules.unit_values or {k: v for k, v in model.unit_values.items() if f"{v:g}" not in bad},
        shared_caps=rules.shared_caps or [s for s in model.shared_caps if f"{s.cap_usd:g}" not in bad],
        test_pricing=rules.test_pricing or model.test_pricing,
        named_ads=sorted(set(rules.named_ads) | set(model.named_ads)),
    )
    if spec.test_pricing and model.test_pricing and model.test_pricing.result_needed_by:
        spec.test_pricing.result_needed_by = model.test_pricing.result_needed_by
    return spec, notes


# ---- creative analyst ---------------------------------------------------------------------------
class CreativeObservation(BaseModel):
    on_screen_text: list[str] = Field(description="Text visible on screen or in the image, verbatim")
    visual_description: str = Field(description="What the viewer sees, in one or two sentences")
    product_or_action_shown: str = Field(description="Product, app screen or action shown, or 'none'")


CREATIVE_SYSTEM = """You describe an ad creative precisely and briefly. Report only what is visible or
audible in the supplied media. Quote on-screen text verbatim. Do not guess at performance."""


def observe(llm: GeminiClient, media_path: str, case_id: str, start_ms: int | None = None,
            end_ms: int | None = None) -> CreativeObservation | None:
    path = DATASET_DIR / media_path
    if not path.exists():
        return None
    mime = mimetypes.guess_type(path.name)[0] or ("video/mp4" if path.suffix == ".mp4" else "image/jpeg")
    part = MediaPart(path, mime, start_ms / 1000 if start_ms is not None else None,
                     end_ms / 1000 if end_ms is not None else None)
    window = f" Focus on {start_ms / 1000:g}s to {end_ms / 1000:g}s." if start_ms is not None else ""
    return llm.generate("observe", CREATIVE_SYSTEM, [part, f"Describe this creative.{window}"],
                        CreativeObservation, case_id=case_id)


# ---- composer -----------------------------------------------------------------------------------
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


COMPOSER_SYSTEM = """You are a marketing analyst writing the explanation for a budget plan that has
already been decided. The fact sheet holds every number you may use.
Rules:
- Never change the plan or invent a number, ID, date or creative detail. Use only values in the fact sheet.
- Answer every ask listed in the fact sheet, briefly and concretely.
- For each completed comparison, explain what changed, how both metrics moved per arm, which arms meet the
  secondary limit, and whether a single element can be credited (only if the comparison isolates it).
- Propose a test only if the asks call for one or more evidence would change the decision. Name each arm by
  what the viewer sees (for example "current opening 00:00-00:03" versus "opens with the 00:03-00:04 phone
  shot"). "varied" lists only the element under test. "held_fixed" lists the audience or region, copy, CTA,
  offer, placement, dates and spend per arm that stay the same. The decision_rule must switch on the primary
  metric (the client's objective) and require the secondary metric to stay within its limit after both arms
  settle. Engagement figures such as CTA clicks may explain why the test is worth running but never decide it.
- When a completed comparison changed several elements and the question asks about one of them (a "claim"
  about one element), the follow-up test varies exactly that element and holds the other changed elements
  fixed at the winning arm's version.
- Creative recommendations must cite a timestamp window, image detail or exact copy line from the fact sheet.
  When creative_observations include on-screen text, quote it verbatim in proposed_change or reference.
- The rationale answers the asks in order. When a result is pending or arrives after the cutoff, say that it
  cannot change today's booking because only evidence available by the cutoff counts.
- Plain, short sentences. No marketing hype."""


def compose(llm: GeminiClient, case_id: str, facts: dict) -> Composition | None:
    return llm.generate("compose", COMPOSER_SYSTEM,
                        ["Fact sheet (JSON):\n" + json.dumps(facts, ensure_ascii=False, sort_keys=True, default=str)],
                        Composition, case_id=case_id)
