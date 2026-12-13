"""LLM analyst: a bounded, tool-using investigation loop whose decisions Python executes and checks.

State carried through the loop (all of it is shown to the model every round):
- the fact sheet (evidence at the cutoff, every option and why it can or cannot be funded);
- the plan constraints the model has stated, as Python verified them (accepted and rejected);
- the booked plan: always the certified optimizer's plan under the accepted constraints;
- the investigation history (tool calls and their results, argument errors included).

Each round the model may state or revise `plan_constraints`, call up to MAX_CALLS_PER_ROUND tools, or
finish. Tools are available in every round. If the rounds run out, one finish-only call follows.
A finished answer is checked against the booked plan (`check_answer`); when it disagrees, the model
gets the problems and up to MAX_CORRECTIONS chances to fix its constraints or its text. Problems
that remain are returned to the caller, recorded in the trace and reported by the evaluator; they
are never patched over.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import report
from .allocator import allocate
from .evidence import CaseEvidence, labels_of, visible
from .language import Composition, _compact, observe
from .spec import PlanConstraints, RequestSpec, number_in, validate_constraints

MAX_ROUNDS = 3
MAX_CALLS_PER_ROUND = 5
MAX_CORRECTIONS = 2


# ---- reply schemas ------------------------------------------------------------------------------------
class ToolCall(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class AgentStep(BaseModel):
    notes: str = Field(description="Short working notes: what you know, what is missing, why these tools")
    plan_constraints: PlanConstraints | None = Field(
        None, description="The full set of constraints the booked plan must respect; null = keep the current set")
    tool_calls: list[ToolCall] = Field(default_factory=list, description="Tools to run now; empty when finishing")
    final: Composition | None = Field(None, description="Set only when finishing")


class FinalStep(BaseModel):
    plan_constraints: PlanConstraints | None = Field(None, description="null = keep the current set")
    final: Composition


# ---- tool argument schemas (extra arguments are errors, reported back to the model) -------------------
class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(_Args):
    pass


class AdScope(_Args):
    ad: str
    scope: str | None = Field(None, description="Scope ID; omit for every scope of the ad in this case")


class AdOnly(_Args):
    ad: str


class ComparisonArgs(_Args):
    comparison_id: str


class InspectArgs(_Args):
    ad: str
    start_s: float | None = Field(None, ge=0)
    end_s: float | None = Field(None, ge=0)


class StressArgs(_Args):
    ad: str
    scope: str
    extra_failures: int = Field(1, ge=1, le=1000)


class FeasibilityArgs(_Args):
    per_arm_usd: float = Field(gt=0)
    one_time_fee_usd: float = Field(0, ge=0)
    result_needed_by: str | None = None

    @field_validator("result_needed_by")
    @classmethod
    def _iso(cls, v):
        if v is not None:
            date.fromisoformat(v)
        return v


class CalcArgs(_Args):
    expression: str
    label: str = ""


TOOL_ARGS: dict[str, type[_Args]] = {
    "get_brief": NoArgs, "get_report_history": AdScope, "get_ad_limits": AdScope,
    "get_ab_test": ComparisonArgs, "get_video_segments": AdOnly, "inspect_creative": InspectArgs,
    "get_ad": AdOnly, "get_peer_evidence": AdOnly, "stress_test": StressArgs,
    "test_feasibility": FeasibilityArgs, "calculate": CalcArgs,
}

TOOL_DOCS = """Tools (read-only, cutoff-enforced). Arguments are checked; a wrong argument returns an error.
- get_brief(): the campaign brief (goal, audience, qualifying outcome, budget, deadline).
- get_report_history(ad, scope?): every visible outcome/funnel snapshot with dates, measurement definitions
  and how trustworthy each definition is, plus secondary-metric snapshots (all scopes of the ad if omitted).
- get_ad_limits(ad, scope?): every ad-limit version reported by the cutoff, with effective dates and reasons
  (all scopes of the ad if omitted).
- get_ab_test(comparison_id): arms, deliveries, assignment notes, what changed and what was held fixed, and
  recomputed per-arm results. Use before crediting any creative element.
- get_video_segments(ad): timestamp windows with playbacks and CTA clicks per 100 playbacks.
- inspect_creative(ad, start_s?, end_s?): a vision model looks at the ad's image, or at time-labelled frames
  of its video (a window if given, else the whole video). Works for client and peer ads of this campaign.
- get_ad(ad): copy, CTA, media type and source (client or peer) of any ad in this campaign.
- get_peer_evidence(ad): a peer ad's deliveries and outcomes, with region, audience and dates.
- stress_test(ad, scope, extra_failures): the secondary rate if that many more failures occur.
- test_feasibility(per_arm_usd, one_time_fee_usd?, result_needed_by?): cost of a two-arm test against the
  budget left after the booked plan, and whether results settle in time. Prices must be stated in the
  question.
- calculate(expression, label): exact arithmetic (+ - * / and parentheses) for any figure you need."""

SYSTEM = f"""You are a marketing analyst deciding where a client's budget goes. Python built the fact sheet from
the evidence available at the cutoff date: every ad/market option with its metrics and, if it cannot be funded,
why; and the plan a certified optimizer books when no client-specific constraint applies.

How decisions are executed:
- You decide the constraints; Python executes them. Put every constraint the booked plan must respect in
  "plan_constraints": an option the client rules out or that evidence rules out (exclusions), a minimum
  number of confirmed outcomes, a value per qualifying unit, or a cap shared by several ads.
- Each constraint needs support Python can verify: the exact words of the question (copy them verbatim into
  "quote"; every number in the constraint must be in the quote), or for an evidence-based exclusion the ID
  of a visible record about that option ("source_id"). Unsupported constraints are rejected and you are told why.
- The booked plan is always the optimizer's plan under your accepted constraints. You never set amounts. You
  cannot fund an option that fails eligibility, confirmed outcomes, the secondary limit or a cap.
- When finishing, "funded_options" must list exactly the ad/scope pairs of the booked plan you recommend. If
  you disagree with the booked plan, change plan_constraints first; you will see the new plan before finishing.

Work like an analyst: read what the question asks, find evidence gaps that could change the plan or an answer,
call tools to close them, and stop when the evidence is sufficient. Do not call tools whose answer is already
in the fact sheet. At most {MAX_ROUNDS} rounds of up to {MAX_CALLS_PER_ROUND} tool calls.

Rules:
- Only evidence reported by the cutoff counts. Pending results cannot change today's booking.
- Judge options on the client's primary metric; the secondary metric limit is a hard constraint.
- Use funnel counts (installs, clicks, form submissions, orders started) only to explain, never to fund.
- Credit a creative element only if a completed comparison isolates it.
- Do no arithmetic yourself: quote numbers from the fact sheet or tool results, or use calculate.
- Add a proposed test or creative recommendation only when the question asks for one, or when an unsettled
  result could change the decision. When a proposed test changes a creative element, also add a creative
  recommendation for the new variant (element, the current copy line, image detail or timestamp, the change).
- The final answer: the rationale answers every ask in order and says what would change the plan; "analyzed"
  has one entry per completed comparison in the fact sheet, using per-arm results; proposed tests name arms by
  what the viewer sees, vary one element, hold the rest fixed, and have a decision rule that names the
  primary metric and the secondary limit (with its % value); creative notes cite a timestamp, image detail or
  copy line and a real record ID (ad_..., video-segment_..., ab-test_...).

{TOOL_DOCS}

Reply with one JSON object: {{"notes": "...", "plan_constraints": null or {{...}}, "tool_calls": [...],
"final": null}} while investigating, or with "tool_calls": [] and "final" filled to finish."""

PRIMARY_WORDS = {"cost_per_outcome": ("cost per", "cpo"), "net_value": ("net value", "contribution", "value per"),
                 "max_confirmed_outcomes": ("confirmed", "outcomes")}


class Toolbox:
    def __init__(self, store, llm, ev: CaseEvidence):
        self.store, self.llm, self.ev = store, llm, ev
        self.req = ev.req
        self.left = float(ev.req["budget_usd"])   # unallocated budget of the booked plan (kept current)
        self.extra_refs: list[dict] = []
        self.observations: list[dict] = []
        self.feasibility: dict = {}
        self.arg_errors = 0

    def _cell(self, ad, scope=None):
        for c in self.ev.cells:
            if c.ad == ad and (scope is None or c.scope == scope):
                return c
        return None

    def run(self, call: ToolCall) -> dict:
        schema = TOOL_ARGS.get(call.name)
        if schema is None:
            self.arg_errors += 1
            return {"error": f"unknown tool {call.name!r}", "available_tools": sorted(TOOL_ARGS)}
        try:
            args = schema.model_validate(call.args)
        except ValidationError as exc:
            self.arg_errors += 1
            return {"error": f"invalid arguments for {call.name}; the call was not run",
                    "problems": [f"{'.'.join(map(str, e['loc'])) or 'args'}: {e['msg']}" for e in exc.errors()],
                    "expected": {k: str(f.annotation) for k, f in schema.model_fields.items()}}
        return getattr(self, "t_" + call.name)(**args.model_dump())

    # ---- tools ------------------------------------------------------------------------------------------
    def t_calculate(self, expression, label=""):
        import ast
        import operator as op
        ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.USub: op.neg}

        def ev(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return float(node.value)
            if isinstance(node, ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.operand))
            raise ValueError("only numbers, + - * / and parentheses are allowed")
        try:
            value = ev(ast.parse(str(expression), mode="eval").body)
        except (ValueError, SyntaxError, ZeroDivisionError) as exc:
            return {"error": str(exc)}
        return {"label": label, "expression": str(expression), "value": report.num(value, 2)}

    def t_get_brief(self):
        text = self.store.briefs.get(self.req["campaign_id"], "")
        return {"brief": re.sub(r"\n{2,}", "\n", re.sub(r"[#*`]", "", text)).strip()[:1500]}

    def t_get_report_history(self, ad, scope=None):
        cells = [c for c in self.ev.cells if c.ad == ad and (scope is None or c.scope == scope)]
        if not cells:
            return {"error": f"no {ad} delivery {'in ' + scope + ' ' if scope else ''}for this case",
                    "options": sorted({f"{c.ad}/{c.scope}" for c in self.ev.cells})}
        return {c.scope: self._history(c) for c in cells}

    def _history(self, c):
        as_of, out, labels = self.req["as_of"], [], labels_of(self.store)
        for did in c.deliveries + [d for d, _ in c.excluded_deliveries]:
            for r in sorted(visible(self.store.outcomes_by_delivery.get(did, []), as_of), key=lambda r: r["reported_on"]):
                d = r["measurement_definition"]
                out.append({"id": r["report_id"], "delivery": did, "event": r["event"], "stage": r["stage"],
                            "count": r["count"], "reported_on": r["reported_on"], "settles_on": r["settles_on"],
                            "definition": d, "trust": labels.authority_label(d),
                            "trust_reason": labels.definitions.get(d, {}).get("reason")})
            for r in visible(self.store.secondary_by.get((did, self.req["secondary_metric"]), []), as_of):
                out.append({"id": r["report_id"], "delivery": did, "metric": r["metric"], "numerator": r["numerator"],
                            "denominator": r["denominator"], "window_days": r["window_days"],
                            "reported_on": r["reported_on"], "settles_on": r["settles_on"]})
        return {"snapshots": out, "used_for_plan": c.outcome_reports + c.secondary_reports,
                "excluded_deliveries": c.excluded_deliveries}

    def t_get_ad_limits(self, ad, scope=None):
        cells = [c for c in self.ev.cells if c.ad == ad and (scope is None or c.scope == scope)]
        if not cells:
            return {"error": f"no {ad} delivery {'in ' + scope + ' ' if scope else ''}for this case",
                    "options": sorted({f"{c.ad}/{c.scope}" for c in self.ev.cells})}
        out = {}
        for c in cells:
            rows = [r for r in self.store.limits_by.get((c.scope, ad), []) if r["reported_on"] <= self.req["as_of"]]
            out[c.scope] = {"versions": [{"id": r["limit_id"], "max_spend_usd": r["max_spend_usd"],
                                          "remaining_units": r["remaining_capacity"], "effective_on": r["effective_on"],
                                          "reported_on": r["reported_on"], "reason": r["reason"]}
                                         for r in sorted(rows, key=lambda r: r["effective_on"])],
                            "applies_today": c.limit_id}
        return out

    def t_get_ab_test(self, comparison_id):
        if comparison_id not in self.ev.ab_tests:
            return {"error": "comparison not visible at the cutoff for this case",
                    "visible_comparisons": sorted(self.ev.ab_tests)}
        rows, labels = self.ev.ab_tests[comparison_id], labels_of(self.store)
        arms = report.arm_results(self.store, self.ev, comparison_id)
        return {"rows": [{"arm": r["arm_id"], "delivery": r["delivery_id"],
                          "ad": self.store.delivery_by_id[r["delivery_id"]]["ad_id"],
                          "assignment": r["assignment_method"][:300],
                          "assignment_label": labels.assignment(r["assignment_method"]),
                          "changed": r["changed_element"][:300], "held_fixed": r["held_fixed"][:200]} for r in rows],
                "arm_results": [{"arm": a["arm_id"], "ads": a["ads"], "spend_usd": report.num(a["spend"]),
                                 "outcomes": a["outcomes"] if a["status"] == "confirmed" else None,
                                 "cost_per_outcome": report.num(a["cpo"]), "secondary_pct": report.num(a["rate"]),
                                 "secondary_counts": [a["num"], a["den"]], "meets_limit": a["meets"],
                                 "excluded_deliveries": a["excluded"]} for a in arms]}

    def t_get_video_segments(self, ad):
        out = []
        for c in self.ev.cells:
            if c.ad != ad:
                continue
            for did in c.deliveries:
                for s in self.ev.segments.get(did, []):
                    out.append({"id": s["segment_report_id"], "delivery": did, "scope": c.scope,
                                "window": f"{report.mmss(s['segment_start_ms'])}-{report.mmss(s['segment_end_ms'])}",
                                "start_s": s["segment_start_ms"] / 1000, "end_s": s["segment_end_ms"] / 1000,
                                "playbacks_at_start": s["playbacks_at_start"], "playbacks_at_end": s["playbacks_at_end"],
                                "cta_clicks": s["cta_clicks"],
                                "cta_per_100_playbacks": report.num(100 * s["cta_clicks"] / s["playbacks_at_start"]) if s["playbacks_at_start"] else None})
        for s in out:
            self.extra_refs.append({"source_id": s["id"], "detail": f"{s['window']}: {s['cta_clicks']} CTA clicks from "
                                                                     f"{s['playbacks_at_start']} playbacks."})
        return {"segments": out} if out else {"error": "no segment metrics visible for this ad"}

    def t_inspect_creative(self, ad, start_s=None, end_s=None):
        a = self.store.ads.get(ad)
        if not a or a["campaign_id"] != self.req["campaign_id"]:
            return {"error": "ad not in this campaign"}
        if not a["media_path"]:
            return {"ad": ad, "copy": a["ad_copy"], "cta": a["cta"], "media": "none (text-only ad)"}
        if (start_s is None) != (end_s is None) or (start_s is not None and end_s <= start_s):
            return {"error": "give both start_s and end_s with end_s > start_s, or neither"}
        obs = observe(self.llm, a["media_path"], self.req["case_id"],
                      int(start_s * 1000) if start_s is not None else None,
                      int(end_s * 1000) if end_s is not None else None)
        if obs is None:
            return {"error": f"media file {a['media_path']} is not available"}
        rec = {"ad": ad, "window": f"{start_s:g}-{end_s:g}s" if start_s is not None else "full", **obs.model_dump()}
        self.observations.append(rec)
        self.extra_refs.append({"source_id": ad, "detail": f"{ad} creative inspected ({rec['window']}): "
                                                           f"{obs.visual_description[:160]}"})
        return rec

    def t_get_ad(self, ad):
        a = self.store.ads.get(ad)
        if not a or a["campaign_id"] != self.req["campaign_id"]:
            return {"error": "ad not in this campaign"}
        return {"ad": ad, "brand": a["brand"], "source": a["ad_source"], "copy": a["ad_copy"], "cta": a["cta"],
                "media": a["media_path"].rsplit(".", 1)[-1] if a["media_path"] else "none"}

    def t_get_peer_evidence(self, ad):
        a = self.store.ads.get(ad)
        if not a or a["ad_source"] != "peer" or a["campaign_id"] != self.req["campaign_id"]:
            return {"error": "not a peer ad of this campaign",
                    "peer_ads": [p["ad_id"] for p in self.ev.peer_ads]}
        out = []
        for d in self.store.deliveries_by_ad.get(ad, []):
            if d["delivery_date"] > self.req["as_of"]:
                continue
            s = self.store.scope_by_id.get(d["scope_id"], {})
            evs = [{"event": r["event"], "count": r["count"], "definition": r["measurement_definition"]}
                   for r in visible(self.store.outcomes_by_delivery.get(d["delivery_id"], []), self.req["as_of"])]
            out.append({"delivery": d["delivery_id"], "date": d["delivery_date"], "region": s.get("region"),
                        "audience": s.get("audience"), "spend_usd": d["spend_usd"], "events": evs})
        self.extra_refs.append({"source_id": ad, "detail": f"{a['brand']} peer ad; benchmark only if goal, audience and window match."})
        return {"ad": ad, "brand": a["brand"], "copy": a["ad_copy"], "deliveries": out,
                "client_success_event": self.req["success_event"]}

    def t_stress_test(self, ad, scope, extra_failures=1):
        c = self._cell(ad, scope)
        if c is None or not c.sec_den or c.sec_num is None:
            return {"error": "no confirmed secondary cohort for that ad and scope"}
        k = int(extra_failures)
        new = 100.0 * ((c.sec_num + k) if self.ev.operator == "<=" else (c.sec_num - k)) / c.sec_den
        return {"ad": ad, "scope": scope, "current_pct": report.num(c.rate), "counts": [c.sec_num, c.sec_den],
                "extra_failures": k, "new_pct": report.num(new), "still_meets_limit": self.ev.passes(new),
                "limit": f"{self.ev.operator} {report.num(self.ev.limit)}%"}

    def t_test_feasibility(self, per_arm_usd, one_time_fee_usd=0, result_needed_by=None):
        q = self.req["question"]
        bad = [v for v in (per_arm_usd, one_time_fee_usd) if v and not number_in(v, q)]
        if bad:
            return {"error": f"prices {bad} are not stated in the question"}
        cost = 2 * float(per_arm_usd) + float(one_time_fee_usd or 0)
        out = {"estimated_cost_usd": report.num(cost), "available_for_test_usd": report.num(self.left),
               "fits_budget": self.left + 1e-9 >= cost, "shortfall_usd": report.num(max(0.0, cost - self.left))}
        if result_needed_by:
            # Both arms start at the decision deadline; results settle after the secondary metric's review
            # window plus the reporting lag between a window closing and its report (median in the data).
            window = max((c.sec_window_days or 0) for c in self.ev.cells) if self.ev.cells else 7
            ready = date.fromisoformat(self.req["decision_deadline"]) + timedelta(days=1 + window + reporting_lag(self.store))
            out.update(estimated_result_date=ready.isoformat(), fits_deadline=ready.isoformat() <= result_needed_by)
        self.feasibility = out
        return out


_LAG: dict[int, int] = {}


def reporting_lag(store) -> int:
    """Median days from a secondary window's end to its settled report, measured from the data itself."""
    if id(store) not in _LAG:
        gaps = []
        for r in store.secondary:
            d = store.delivery_by_id.get(r["delivery_id"])
            if d and r["settles_on"] and r["window_days"] is not None:
                end = date.fromisoformat(d["delivery_date"]) + timedelta(days=r["window_days"])
                gaps.append((date.fromisoformat(r["settles_on"]) - end).days)
        gaps = sorted(g for g in gaps if g >= 0)
        _LAG[id(store)] = gaps[len(gaps) // 2] if gaps else 3
    return _LAG[id(store)]


# ---- decision execution and answer checks -------------------------------------------------------------
def plan_view(plan, left) -> dict:
    return {"booked": [{"ad": f.cell.ad, "scope": f.cell.scope, "region": f.cell.region, "usd": report.num(f.usd),
                        "limited_by": f.stopped_by} for f in plan], "unallocated_usd": report.num(left)}


def known_ids(store, ev) -> set[str]:
    ids = {ev.req["case_id"]} | {s["scope_id"] for s in ev.scopes} | set(ev.ab_tests)
    ids |= {a["ad_id"] for a in store.ads.values() if a["campaign_id"] == ev.req["campaign_id"]}
    for c in ev.cells:
        ids |= set(c.deliveries) | set(c.outcome_reports) | set(c.superseded_reports) | set(c.secondary_reports)
        if c.limit_id:
            ids.add(c.limit_id)
        for did in c.deliveries:
            ids |= {s["segment_report_id"] for s in ev.segments.get(did, [])}
    return ids


def check_answer(final: Composition, plan, store, ev, spec: RequestSpec | None = None) -> list[str]:
    """Deterministic checks that the written answer matches the executed decision and the contract."""
    from .allocator import gate
    problems = []
    booked = {(f.cell.ad, f.cell.scope) for f in plan}
    claimed = {(o.ad, o.scope) for o in final.funded_options}
    if claimed != booked:
        def why_not(ad, scope):
            cell = next((c for c in ev.cells if (c.ad, c.scope) == (ad, scope)), None)
            if cell is None:
                return "not an ad/scope option of this case"
            blocked = gate(cell, spec or RequestSpec())
            return (f"cannot be booked: {blocked}" if blocked else
                    "fundable, but the optimizer gave the budget and caps to higher-value options")
        missing = [f"{a}/{s} (booked by the optimizer under your accepted constraints)" for a, s in sorted(booked - claimed)]
        extra = [f"{a}/{s} ({why_not(a, s)})" for a, s in sorted(claimed - booked)]
        problems.append("funded_options does not match the booked plan"
                        + (f"; booked but not listed: {', '.join(missing)}" if missing else "")
                        + (f"; listed but not booked: {', '.join(extra)}" if extra else "")
                        + ". An option that cannot be booked cannot be funded: describe it as not funded. Change "
                          "plan_constraints only if a verifiable constraint is missing; otherwise make funded_options "
                          "and the rationale match the booked plan.")
    ids = known_ids(store, ev)
    for c in final.creative:
        if c.source_id not in ids:
            problems.append(f"creative recommendation cites {c.source_id!r}, which is not a record of this case")
    missing_tests = sorted(set(ev.ab_tests) - {a.comparison_id for a in final.analyzed})
    if missing_tests:
        problems.append(f"no analyzed entry for completed comparison(s) {missing_tests}")
    words = PRIMARY_WORDS[ev.req["objective"]]
    for t in final.proposed_tests:
        rule = re.sub(r"[_\-]+", " ", t.decision_rule.lower())   # "cost_per_outcome" names the metric too
        if not any(w in rule for w in words):
            problems.append(f"proposed test {t.arms}: the decision rule does not name the primary metric")
        if not number_in(ev.limit, rule):
            problems.append(f"proposed test {t.arms}: the decision rule does not state the "
                            f"{report.num(ev.limit)}% secondary limit")
    return problems


def investigate(store, llm, ev: CaseEvidence, base_plan, base_left, facts: dict, trace: list):
    """Run the loop. Returns (composition, spec, plan, left, toolbox, unresolved_problems).

    LLM and provider failures raise; the caller reports the case as failed."""
    tools = Toolbox(store, llm, ev)
    tools.left = base_left
    sheet = json.dumps(_compact(facts), ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))
    trace.append({"step": "fact_sheet", "sheet": sheet})
    state = {"spec": RequestSpec(), "accepted": [], "rejected": [], "plan": base_plan, "left": base_left}
    history: list[str] = []

    def apply(pc: PlanConstraints | None, rnd) -> bool:
        """Validate and execute stated constraints. Returns True if the booked plan changed."""
        if pc is None:
            return False
        spec, accepted, rejected = validate_constraints(pc, store, ev)
        plan, left, cert = allocate(ev, spec)
        before = sorted((f.cell.ad, f.cell.scope, f.usd) for f in state["plan"])
        after = sorted((f.cell.ad, f.cell.scope, f.usd) for f in plan)
        state.update(spec=spec, accepted=accepted, rejected=rejected, plan=plan, left=left)
        tools.left = left
        trace.append({"step": "constraints", "round": rnd, "accepted": accepted, "rejected": rejected,
                      "plan": after, "certificate": cert, "changed": before != after})
        history.append(f"[round {rnd}] constraints: accepted {json.dumps(accepted, ensure_ascii=False)}; "
                       f"rejected {rejected}; booked plan now {json.dumps(plan_view(plan, left))}")
        return before != after

    def state_part() -> str:
        return ("Current state:\n" + json.dumps({
            "accepted_constraints": state["accepted"], "rejected_constraints": state["rejected"],
            **plan_view(state["plan"], state["left"])}, ensure_ascii=False))

    final = None
    for rnd in range(1, MAX_ROUNDS + 1):
        parts = ["Fact sheet (JSON):\n" + sheet, state_part()]
        if history:
            parts.append("Investigation so far:\n" + "\n".join(history))
        parts.append(f"Round {rnd} of {MAX_ROUNDS}: state or revise plan_constraints, call tools for missing "
                     "evidence, or finish if you have enough.")
        step = llm.generate("agent", SYSTEM, parts, AgentStep, case_id=ev.req["case_id"])
        calls = step.tool_calls[:MAX_CALLS_PER_ROUND]
        trace.append({"step": "agent", "round": rnd, "notes": step.notes[:400],
                      "tool_calls": [c.model_dump() for c in calls],
                      "states_constraints": step.plan_constraints is not None,
                      "finished": step.final is not None and not calls})
        changed = apply(step.plan_constraints, rnd)
        for call in calls:
            result = tools.run(call)
            text = json.dumps(_compact(result), ensure_ascii=False, default=str, separators=(",", ":"))
            history.append(f"[round {rnd}] {call.name}({json.dumps(call.args, ensure_ascii=False)}) -> {text[:1800]}")
            trace.append({"step": "tool_result", "round": rnd, "name": call.name, "args": call.args,
                          "result": text[:1800]})
        if step.final is not None and not calls:
            final = step.final
            break
        if not calls and step.plan_constraints is None:
            history.append(f"[round {rnd}] no tools called, no constraints and no final answer")
        elif changed and step.final is not None:
            history.append(f"[round {rnd}] your constraints changed the booked plan; finish against the new plan")

    if final is None:
        # Rounds used up: one finish-only call; it may still revise the constraints.
        parts = ["Fact sheet (JSON):\n" + sheet, state_part(), "Investigation so far:\n" + "\n".join(history),
                 "The investigation is over. Write the final answer now from the evidence above."]
        done = llm.generate("agent_finish", SYSTEM, parts, FinalStep, case_id=ev.req["case_id"])
        trace.append({"step": "agent", "round": MAX_ROUNDS + 1, "notes": "finish-only call after the round limit",
                      "tool_calls": [], "states_constraints": done.plan_constraints is not None, "finished": True})
        apply(done.plan_constraints, MAX_ROUNDS + 1)
        final = done.final

    problems = check_answer(final, state["plan"], store, ev, state["spec"])
    trace.append({"step": "answer_check", "attempt": 0, "problems": problems})
    for attempt in range(1, MAX_CORRECTIONS + 1):
        if not problems:
            break
        parts = ["Fact sheet (JSON):\n" + sheet, state_part(), "Investigation so far:\n" + "\n".join(history),
                 "Your final answer:\n" + final.model_dump_json(),
                 "Python checked your answer against the booked plan and the output contract and found:\n- "
                 + "\n- ".join(problems)
                 + "\nReturn a corrected final answer. If the booked plan is not what you intend, change "
                   "plan_constraints (with verifiable support); otherwise make funded_options and the text match it."]
        fix = llm.generate("agent_correct", SYSTEM, parts, FinalStep, case_id=ev.req["case_id"])
        apply(fix.plan_constraints, f"correction {attempt}")
        final = fix.final
        problems = check_answer(final, state["plan"], store, ev, state["spec"])
        trace.append({"step": "answer_check", "attempt": attempt, "problems": problems})

    trace.append({"step": "decision", "constraints": state["accepted"], "rejected_constraints": state["rejected"],
                  "plan": sorted((f.cell.ad, f.cell.scope, f.usd) for f in state["plan"]),
                  "baseline_plan": sorted((f.cell.ad, f.cell.scope, f.usd) for f in base_plan),
                  "unresolved_problems": problems, "tool_argument_errors": tools.arg_errors})
    return final, state["spec"], state["plan"], state["left"], tools, problems
