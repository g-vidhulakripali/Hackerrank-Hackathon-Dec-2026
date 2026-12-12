"""Request specification: what the question asks and any constraints stated only in its text.

The Gemini interpreter fills this; `extract_rules` is the deterministic fallback and the check
that every number the model returns actually appears in the question.
"""
from __future__ import annotations

import re

from pydantic import BaseModel, Field


class SharedCap(BaseModel):
    ads: list[str] = Field(description="Ad IDs covered together by the shared cap")
    cap_usd: float = Field(description="Shared cap in USD that is effective by the request cutoff")


class TestPricing(BaseModel):
    per_arm_usd: float | None = Field(None, description="Minimum media per test arm in USD, if stated")
    one_time_fee_usd: float | None = Field(None, description="One-time setup fee in USD, if stated")
    result_needed_by: str | None = Field(None, description="Date (YYYY-MM-DD) the test result is needed by, if stated")


class RequestSpec(BaseModel):
    asks: list[str] = Field(description="Each distinct thing the question asks for, as short imperative phrases")
    wants_creative: bool = Field(description="Question asks about creative content: copy, image, video, timestamp or a new creative brief")
    wants_test: bool = Field(description="Question asks to analyze a completed comparison or propose a future test")
    wants_peer: bool = Field(description="Question refers to a peer or competitor ad")
    wants_booking_order: bool = Field(description="Question asks for the order in which to place bookings")
    stress_extra_failures: int | None = Field(None, description="Extra secondary-metric failures to stress-test, if asked (e.g. one more return = 1)")
    min_outcomes: int | None = Field(None, description="Minimum confirmed outcomes required before funding an option, if stated")
    unit_values: dict[str, float] = Field(default_factory=dict, description="Per-ad value or contribution per qualifying unit in USD, keyed by ad ID, if stated")
    shared_caps: list[SharedCap] = Field(default_factory=list)
    test_pricing: TestPricing | None = None
    named_ads: list[str] = Field(default_factory=list, description="Ad IDs named in the question")


CREATIVE = re.compile(r"timestamp|opening|segment|video|frame|playback|scene|image|still|photo|copy|wording|"
                      r"sentence|headline|caption|creative brief|crop|message", re.I)
TEST = re.compile(r"\btest\b|experiment|comparison|\barms?\b|finished test|completed", re.I)
PEER = re.compile(r"peer|competitor|benchmark|borrow|Meesho|Dunkin|Lindt|Ford Pro|Anker|Square|Best Buy|"
                  r"New Balance|Gong cha|Pixel", re.I)
ORDER = re.compile(r"\border\b in which|spending order|sequence|reserve .* first|which .* first", re.I)


def extract_rules(req: dict) -> RequestSpec:
    q = req["question"]
    as_of = req["as_of"]
    spec = RequestSpec(asks=[], wants_creative=bool(CREATIVE.search(q)), wants_test=bool(TEST.search(q)),
                       wants_peer=bool(PEER.search(q)), wants_booking_order=bool(ORDER.search(q)),
                       named_ads=sorted(set(re.findall(r"ad_\d+", q))))
    m = re.search(r"at least (\d+) (?:confirmed|qualifying|settled)", q, re.I)
    if m:
        spec.min_outcomes = int(m.group(1))
    vals = {ad: float(v) for v, ad in re.findall(r"\$(\d+(?:\.\d+)?) per qualifying unit for (ad_\d+)", q)}
    vals.update({ad: float(v) for v, ad in re.findall(r"and \$(\d+(?:\.\d+)?) for (ad_\d+)", q)})
    spec.unit_values = vals
    m = re.search(r"shared cap covers ((?:ad_\d+(?:, | and )?)+) together", q)
    if m:
        caps = re.findall(r"shared cap published and effective on (\d{4}-\d\d-\d\d) (?:was|is) \$(\d+(?:\.\d+)?)", q)
        eff = [float(v) for d, v in sorted(caps) if d <= as_of]
        if eff:
            spec.shared_caps = [SharedCap(ads=sorted(set(re.findall(r"ad_\d+", m.group(1)))), cap_usd=eff[-1])]
    arm = re.search(r"\$(\d+(?:\.\d+)?) (?:of media )?(?:per|for each|each) arm", q, re.I) or \
        re.search(r"(?:per|each) arm[^$]{0,20}\$(\d+(?:\.\d+)?)", q, re.I)
    fee = re.search(r"one-time \$(\d+(?:\.\d+)?)", q, re.I) or re.search(r"\$(\d+(?:\.\d+)?) (?:one-time |setup )?fee", q, re.I)
    if arm or fee:
        spec.test_pricing = TestPricing(per_arm_usd=float(arm.group(1)) if arm else None,
                                        one_time_fee_usd=float(fee.group(1)) if fee else None)
    if re.search(r"one (?:additional|more) (?:return|cancellation|failure|no-show|uninstall|rejection)|"
                 r"second (?:substitution|return)|if one .* (?:failed|reversed|returned)", q, re.I):
        spec.stress_extra_failures = 1
    return spec


def numbers_in_question(spec: RequestSpec, req: dict) -> list[str]:
    """Numbers in the spec that do not appear in the question text (used to reject model guesses)."""
    q = req["question"].replace(",", "")
    bad = []

    def check(v):
        if v is None:
            return
        s = f"{v:g}"
        if s not in q:
            bad.append(s)

    check(spec.min_outcomes)
    for v in spec.unit_values.values():
        check(v)
    for sc in spec.shared_caps:
        check(sc.cap_usd)
    if spec.test_pricing:
        check(spec.test_pricing.per_arm_usd)
        check(spec.test_pricing.one_time_fee_usd)
    return bad
