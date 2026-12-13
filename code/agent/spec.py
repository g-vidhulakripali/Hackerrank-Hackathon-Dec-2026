"""Plan constraints: what the LLM analyst reads from the client's request, and how Python checks it.

The LLM interprets the question; Python never parses its wording. The analyst states each
constraint it finds as structured data with the exact words of the question it relies on (or, for an
exclusion based on evidence, the ID of the record that supports it). `validate_constraints` accepts a
constraint only if it can be verified:

- a client instruction must quote the question verbatim, and every number in the constraint must
  appear in that quote;
- an evidence-based exclusion must cite a record of this case, visible at the cutoff, about that ad
  or market;
- ad and scope IDs must belong to the case.

Constraints can only narrow the plan (exclude options, require a minimum number of outcomes, cap ads
together) or set the per-unit value the client states. They can never fund an option that fails the
mandatory checks (eligibility, confirmed outcomes, the secondary limit, scope and ad caps), because
those checks run inside the optimizer for every plan.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field


# ---- what the optimizer uses ----------------------------------------------------------------------
class SharedCap(BaseModel):
    ads: list[str]
    cap_usd: float


class RequestSpec(BaseModel):
    """Validated constraints applied by the optimizer (empty = no client-specific constraint)."""
    min_outcomes: int | None = None
    unit_values: dict[str, float] = Field(default_factory=dict)
    shared_caps: list[SharedCap] = Field(default_factory=list)
    excluded: list[tuple[str, str | None]] = Field(default_factory=list)   # (ad, scope or None = all scopes)

    def excludes(self, ad: str, scope: str) -> bool:
        return any(a == ad and s in (None, scope) for a, s in self.excluded)


# ---- what the LLM states (part of its reply schema) -----------------------------------------------
class Exclusion(BaseModel):
    ad: str = Field(description="Ad ID to leave out")
    scope: str | None = Field(None, description="Scope ID; null = every scope of this ad")
    basis: Literal["client_instruction", "evidence"]
    quote: str = Field("", description="client_instruction: the exact words of the question that rule it out")
    source_id: str = Field("", description="evidence: the record ID that shows why (ad limit, report, test, segment, ad)")
    reason: str


class MinOutcomes(BaseModel):
    value: int
    quote: str = Field(description="The exact words of the question that state this minimum")


class UnitValue(BaseModel):
    ad: str
    usd: float = Field(description="Value or contribution per qualifying unit, in USD")
    quote: str = Field(description="The exact words of the question that state it")


class SharedCapStated(BaseModel):
    ads: list[str]
    cap_usd: float = Field(description="The cap in force at the cutoff")
    quote: str = Field(description="The exact words of the question that state this cap")


class PlanConstraints(BaseModel):
    """Every constraint from the question (or from evidence) that the booked plan must respect."""
    exclusions: list[Exclusion] = Field(default_factory=list)
    min_outcomes: MinOutcomes | None = None
    unit_values: list[UnitValue] = Field(default_factory=list)
    shared_caps: list[SharedCapStated] = Field(default_factory=list)


# ---- validation -------------------------------------------------------------------------------------
def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"[‐-―]", "-", t)
    return re.sub(r"\s+", " ", t).strip()


def quoted(quote: str, question: str) -> bool:
    """The quote is a verbatim (whitespace- and case-insensitive) part of the question."""
    q = _norm(quote).strip(" .,;:\"'")
    return len(q) >= 6 and q in _norm(question)


def number_in(value: float, text: str) -> bool:
    """The number appears as a whole number token in the text ("5" does not match "15" or "2025")."""
    tokens = {float(t.replace(",", "")) for t in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])", text or "")}
    return any(abs(t - float(value)) < 1e-9 for t in tokens)


def evidence_ids(store, ev, ad: str, scope: str | None) -> set[str]:
    """Record IDs of this case, visible at the cutoff, about this ad (in this scope when given)."""
    as_of = ev.req["as_of"]
    ids = {ad}
    for c in ev.cells:
        if c.ad != ad or (scope and c.scope != scope):
            continue
        ids |= set(c.deliveries) | set(c.outcome_reports) | set(c.superseded_reports) | set(c.secondary_reports)
        ids |= {r["limit_id"] for r in store.limits_by.get((c.scope, c.ad), []) if r["reported_on"] <= as_of}
        for did in c.deliveries:
            ids |= {r["report_id"] for r in store.outcomes_by_delivery.get(did, []) if r["reported_on"] <= as_of}
            ids |= {s["segment_report_id"] for s in ev.segments.get(did, [])}
            ids |= {a["comparison_id"] for a in store.ab_by_delivery.get(did, []) if a["reported_on"] <= as_of}
    return ids


def validate_constraints(pc: PlanConstraints, store, ev) -> tuple[RequestSpec, list[dict], list[str]]:
    """Return (spec for the optimizer, accepted constraints with how each was verified, rejections)."""
    q = ev.req["question"]
    ads = {c.ad for c in ev.cells if c.ad_source == "campaign"}
    scopes = {s["scope_id"] for s in ev.scopes}
    region = {s["scope_id"]: (s["region"] or "") for s in ev.scopes}
    spec, accepted, rejected = RequestSpec(), [], []

    for e in pc.exclusions:
        where = f"exclusion {e.ad}{'/' + e.scope if e.scope else ''}"
        if e.ad not in ads:
            rejected.append(f"{where}: {e.ad} is not a client ad in this case")
            continue
        if e.scope and e.scope not in scopes:
            rejected.append(f"{where}: {e.scope} is not a scope of this case")
            continue
        if e.basis == "client_instruction":
            if not quoted(e.quote, q):
                rejected.append(f"{where}: quote {e.quote!r} is not verbatim text of the question")
                continue
            named = [e.ad, e.scope or ""] + ([region[e.scope]] if e.scope else [region[s] for s in scopes])
            relevance = "quote names the ad, scope or region" if any(
                n and _norm(n) in _norm(e.quote) for n in named) else "quote does not name the ad, scope or region"
            verified = f"verbatim client instruction; {relevance}"
        else:
            if e.source_id not in evidence_ids(store, ev, e.ad, e.scope):
                rejected.append(f"{where}: {e.source_id!r} is not a record of this ad"
                                f"{' in ' + e.scope if e.scope else ''} visible at the cutoff")
                continue
            verified = f"cites {e.source_id}, a visible record of this option"
        spec.excluded.append((e.ad, e.scope))
        accepted.append({"type": "exclusion", "ad": e.ad, "scope": e.scope, "basis": e.basis, "quote": e.quote,
                         "source_id": e.source_id, "reason": e.reason, "verified": verified})

    if pc.min_outcomes is not None:
        m = pc.min_outcomes
        if not quoted(m.quote, q):
            rejected.append(f"min_outcomes {m.value}: quote {m.quote!r} is not verbatim text of the question")
        elif not number_in(m.value, m.quote):
            rejected.append(f"min_outcomes {m.value}: the number is not in the quoted words")
        else:
            spec.min_outcomes = int(m.value)
            accepted.append({"type": "min_outcomes", "value": m.value, "quote": m.quote, "verified": "verbatim"})

    for u in pc.unit_values:
        if u.ad not in ads:
            rejected.append(f"unit value for {u.ad}: not a client ad in this case")
        elif not quoted(u.quote, q) or not number_in(u.usd, u.quote):
            rejected.append(f"unit value {u.usd} for {u.ad}: quote not verbatim or the number is not in it")
        else:
            spec.unit_values[u.ad] = float(u.usd)
            accepted.append({"type": "unit_value", "ad": u.ad, "usd": u.usd, "quote": u.quote, "verified": "verbatim"})

    for sc in pc.shared_caps:
        bad = [a for a in sc.ads if a not in ads]
        if bad or len(sc.ads) < 2:
            rejected.append(f"shared cap {sc.ads}: needs two or more client ads of this case")
        elif not quoted(sc.quote, q) or not number_in(sc.cap_usd, sc.quote):
            rejected.append(f"shared cap {sc.cap_usd} for {sc.ads}: quote not verbatim or the number is not in it")
        else:
            spec.shared_caps.append(SharedCap(ads=sorted(set(sc.ads)), cap_usd=float(sc.cap_usd)))
            accepted.append({"type": "shared_cap", "ads": sorted(set(sc.ads)), "cap_usd": sc.cap_usd,
                             "quote": sc.quote, "verified": "verbatim"})
    return spec, accepted, rejected
