"""LLM analyst: a bounded tool-using investigation loop.

The model receives the baseline fact sheet (cutoff-filtered evidence, gates and a certified plan) and
the question. In each round it may call read-only tools to fill evidence gaps, re-run the allocator
with constraints it found in the question, stress-test a limit, or price a test. It stops when it
has enough evidence (or after MAX_ROUNDS) and returns the final write-up plus which plan to use.

Tools are deterministic and enforce the cutoff; every number the model sees comes from them.
Numeric constraints the model passes to `allocate` or `test_feasibility` must appear verbatim in the
question, otherwise they are rejected. Every plan comes from the certified allocator.
"""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from . import report
from .allocator import allocate, gate
from .evidence import CaseEvidence, authority, visible
from .language import Composition, _compact, observe
from .spec import RequestSpec, SharedCap

MAX_ROUNDS = 3
MAX_CALLS_PER_ROUND = 5


class ToolCall(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class FinalStep(BaseModel):
    final: Composition
    use_plan: Literal["baseline", "last_allocate"] = "baseline"


class AgentStep(BaseModel):
    notes: str = Field(description="Short working notes: what you know, what is missing, why these tools")
    tool_calls: list[ToolCall] = Field(default_factory=list, description="Tools to run now; empty when finishing")
    final: Composition | None = Field(None, description="Set only when finishing")
    use_plan: Literal["baseline", "last_allocate"] = Field(
        "baseline", description="'last_allocate' to adopt the plan from your last allocate call")


TOOL_DOCS = """Tools (all read-only, cutoff-enforced; args as JSON):
- get_brief(): the campaign brief (goal, audience, qualifying outcome, budget, deadline).
- get_report_history(ad, scope): every visible outcome/funnel snapshot with dates and measurement definitions,
  and secondary-metric snapshots. Use when counts were superseded, pending, or a funnel proxy matters.
- get_ad_limits(ad, scope): every ad-limit version reported by the cutoff with effective dates and reasons.
- get_ab_test(comparison_id): arms, deliveries, assignment notes, what changed and what was held fixed, and
  recomputed per-arm results. Use before crediting any creative element.
- get_video_segments(ad): timestamp windows with playbacks and CTA clicks per 100 playbacks.
- inspect_creative(ad, start_s?, end_s?): a vision model's description of the ad's image or video window.
- get_ad(ad): copy, CTA, media type and source (client or peer) of any ad in this campaign.
- get_peer_evidence(ad): a peer ad's own deliveries and outcomes, with region, audience and dates, to judge
  whether it is a fair benchmark.
- allocate(exclude?, min_outcomes?, shared_caps?, unit_values?): re-run the certified allocator.
  exclude: [{"ad","scope","reason"}] for options the question rules out; min_outcomes: int; shared_caps:
  [{"ads":[...],"cap_usd":n}]; unit_values: {"ad_x": usd}. Numbers must appear in the question.
- stress_test(ad, scope, extra_failures): the secondary rate if that many more failures occur.
- test_feasibility(per_arm_usd, one_time_fee_usd?, result_needed_by?): cost of a two-arm test versus the
  budget left after rollout, and whether results settle in time. Numbers must appear in the question.
- calculate(expression, label): exact arithmetic (+ - * / and parentheses) on numbers you have seen, for
  any combined or ratio figure the question needs (pooled cost, shares, rates, differences)."""

SYSTEM = f"""You are a marketing analyst deciding where a client's remaining budget goes. You get a fact sheet
built from evidence available at the cutoff date, with a baseline plan from a certified optimizer.

Work like an analyst: check what the question asks, find evidence gaps that could change the plan or an
answer, call tools to close them, and stop as soon as the evidence is sufficient. Do not call tools whose
answer is already in the fact sheet. At most {MAX_ROUNDS} rounds and {MAX_CALLS_PER_ROUND} calls per round.

Rules:
- Only evidence reported by the cutoff counts. Pending results cannot change today's booking.
- Judge options on the client's primary metric; the secondary metric limit is a hard constraint.
- Use funnel counts (installs, clicks, form submissions, orders started) only to explain, never to fund.
- Keep the baseline plan unless the question states a constraint it does not reflect; then call allocate
  with that constraint and set use_plan to "last_allocate".
- Credit a creative element only if a completed comparison isolates it.
- Do no arithmetic yourself: quote numbers from the fact sheet or tool results, and use calculate for any
  figure that is not already there.
- Add a proposed test or a creative recommendation only when the question asks for one, or when an
  unsettled result could change the decision. Otherwise leave proposed_tests and creative empty.
- When a proposed test changes a creative element, also add a creative recommendation for the new variant:
  the element, a reference to the current copy line, image detail or timestamp, and the exact change.
  Name test arms by what the viewer sees, never "A"/"B" alone.
- When finishing, fill "final": the rationale answers every ask in order; analyzed findings use per-arm
  results; proposed tests name arms by what the viewer sees, vary one element, hold the rest fixed, and
  switch on the primary metric with the secondary limit; creative notes cite a timestamp, image detail
  or copy line and a real source_id (ad_..., video-segment_..., ab-test_...).

{TOOL_DOCS}

Reply with one JSON object: {{"notes": "...", "tool_calls": [{{"name": "...", "args": {{}}}}], "final": null,
"use_plan": "baseline"}} while investigating, or with "tool_calls": [] and "final" filled to finish."""


def _in_question(value, question: str) -> bool:
    return f"{float(value):g}" in question.replace(",", "")


class Toolbox:
    def __init__(self, store, llm, ev: CaseEvidence, spec: RequestSpec, baseline_plan, baseline_left):
        self.store, self.llm, self.ev, self.spec = store, llm, ev, spec
        self.req = ev.req
        self.last_allocate = None   # (plan, left, cert, spec)
        self.baseline = (baseline_plan, baseline_left)
        self.extra_refs: list[dict] = []
        self.observations: list[dict] = []

    def _cell(self, ad, scope=None):
        for c in self.ev.cells:
            if c.ad == ad and (scope is None or c.scope == scope):
                return c
        return None

    def run(self, call: ToolCall) -> dict:
        fn = getattr(self, "t_" + call.name, None)
        if fn is None:
            return {"error": f"unknown tool {call.name}"}
        try:
            return fn(**call.args)
        except TypeError as exc:
            return {"error": f"bad arguments for {call.name}: {exc}"}

    # ---- tools ----------------------------------------------------------------------------------
    def t_calculate(self, expression, label=""):
        """Safe arithmetic on numbers taken from the fact sheet or tool results (+ - * / and parentheses)."""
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

    def t_get_report_history(self, ad, scope):
        c = self._cell(ad, scope)
        if c is None:
            return {"error": "no such ad in that scope for this case"}
        as_of, out = self.req["as_of"], []
        for did in c.deliveries + [d for d, _ in c.excluded_deliveries]:
            for r in sorted(visible(self.store.outcomes_by_delivery.get(did, []), as_of), key=lambda r: r["reported_on"]):
                out.append({"id": r["report_id"], "delivery": did, "event": r["event"], "stage": r["stage"],
                            "count": r["count"], "reported_on": r["reported_on"], "settles_on": r["settles_on"],
                            "definition": r["measurement_definition"],
                            "authority": ["dashboard export", "plain", "signed/final"][authority(r["measurement_definition"])]})
            for r in visible(self.store.secondary_by.get((did, self.req["secondary_metric"]), []), as_of):
                out.append({"id": r["report_id"], "delivery": did, "metric": r["metric"], "numerator": r["numerator"],
                            "denominator": r["denominator"], "window_days": r["window_days"],
                            "reported_on": r["reported_on"], "settles_on": r["settles_on"]})
        return {"snapshots": out, "used_for_plan": c.outcome_reports + c.secondary_reports,
                "excluded_deliveries": c.excluded_deliveries}

    def t_get_ad_limits(self, ad, scope):
        rows = [r for r in self.store.limits_by.get((scope, ad), []) if r["reported_on"] <= self.req["as_of"]]
        c = self._cell(ad, scope)
        return {"versions": [{"id": r["limit_id"], "max_spend_usd": r["max_spend_usd"], "remaining_units": r["remaining_capacity"],
                              "effective_on": r["effective_on"], "reported_on": r["reported_on"], "reason": r["reason"]}
                             for r in sorted(rows, key=lambda r: r["effective_on"])],
                "applies_today": c.limit_id if c else None}

    def t_get_ab_test(self, comparison_id):
        if comparison_id not in self.ev.ab_tests:
            return {"error": "comparison not visible at the cutoff for this case"}
        rows = self.ev.ab_tests[comparison_id]
        arms = report.arm_results(self.store, self.ev, comparison_id)
        return {"rows": [{"arm": r["arm_id"], "delivery": r["delivery_id"], "ad": self.store.delivery_by_id[r["delivery_id"]]["ad_id"],
                          "assignment": r["assignment_method"][:300], "changed": r["changed_element"][:300],
                          "held_fixed": r["held_fixed"][:200]} for r in rows],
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
            return {"copy": a["ad_copy"], "cta": a["cta"], "media": "none (text-only ad)"}
        obs = observe(self.llm, a["media_path"], self.req["case_id"],
                      int(float(start_s) * 1000) if start_s is not None else None,
                      int(float(end_s) * 1000) if end_s is not None else None)
        if obs is None:
            return {"error": "creative inspection unavailable"}
        rec = {"ad": ad, "window": f"{start_s}-{end_s}s" if start_s is not None else "full", **obs.model_dump()}
        self.observations.append(rec)
        self.extra_refs.append({"source_id": ad, "detail": f"{ad} creative inspected: {obs.visual_description[:160]}"})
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
            return {"error": "not a peer ad of this campaign"}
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

    def t_allocate(self, exclude=None, min_outcomes=None, shared_caps=None, unit_values=None):
        q = self.req["question"]
        rejected = []
        spec = self.spec.model_copy(deep=True)
        if min_outcomes is not None:
            if _in_question(min_outcomes, q):
                spec.min_outcomes = int(min_outcomes)
            else:
                rejected.append(f"min_outcomes {min_outcomes} not stated in the question")
        for sc in shared_caps or []:
            if _in_question(sc.get("cap_usd", -1), q):
                spec.shared_caps = [s for s in spec.shared_caps if set(s.ads) != set(sc["ads"])] + \
                    [SharedCap(ads=sc["ads"], cap_usd=float(sc["cap_usd"]))]
            else:
                rejected.append(f"shared cap {sc.get('cap_usd')} not stated in the question")
        for ad_id, v in (unit_values or {}).items():
            if _in_question(v, q):
                spec.unit_values[ad_id] = float(v)
            else:
                rejected.append(f"unit value {v} for {ad_id} not stated in the question")
        excluded = []
        cells = self.ev.cells
        for e in exclude or []:
            for c in cells:
                if c.ad == e.get("ad") and (e.get("scope") in (None, c.scope)):
                    excluded.append((c, e.get("reason", "")))
        saved = [(c, c.eligible) for c, _ in excluded]
        try:
            for c, _ in excluded:
                c.eligible = 0  # temporarily removed from this what-if
            plan, left, cert = allocate(self.ev, spec)
        finally:
            for c, e in saved:
                c.eligible = e
        base_obj = sum(f.usd * f.vpd for f in self.baseline[0])
        self.last_allocate = (plan, left, cert, spec, [(c.ad, c.scope, r) for c, r in excluded])
        return {"plan": [{"ad": f.cell.ad, "scope": f.cell.scope, "usd": report.num(f.usd), "limited_by": f.stopped_by} for f in plan],
                "unallocated_usd": report.num(left), "objective": round(cert["exact_objective"], 4),
                "baseline_objective": round(base_obj, 4), "rejected_args": rejected,
                "excluded": [f"{c.ad}/{c.scope}: {r}" for c, r in excluded]}

    def t_stress_test(self, ad, scope, extra_failures=1):
        c = self._cell(ad, scope)
        if c is None or not c.sec_den:
            return {"error": "no confirmed secondary cohort for that ad and scope"}
        k = int(extra_failures)
        new = 100.0 * ((c.sec_num + k) if self.ev.operator == "<=" else (c.sec_num - k)) / c.sec_den
        return {"ad": ad, "scope": scope, "current_pct": report.num(c.rate), "counts": [c.sec_num, c.sec_den],
                "extra_failures": k, "new_pct": report.num(new), "still_meets_limit": self.ev.passes(new),
                "limit": f"{self.ev.operator} {report.num(self.ev.limit)}%"}

    def t_test_feasibility(self, per_arm_usd, one_time_fee_usd=0, result_needed_by=None):
        q = self.req["question"]
        bad = [v for v in (per_arm_usd, one_time_fee_usd) if v and not _in_question(v, q)]
        if bad:
            return {"error": f"prices {bad} are not stated in the question"}
        plan, left = (self.last_allocate[0], self.last_allocate[1]) if self.last_allocate else self.baseline
        cost = 2 * float(per_arm_usd) + float(one_time_fee_usd or 0)
        out = {"estimated_cost_usd": report.num(cost), "available_for_test_usd": report.num(left),
               "fits_budget": left + 1e-9 >= cost, "shortfall_usd": report.num(max(0.0, cost - left))}
        if result_needed_by:
            from datetime import date, timedelta
            window = max((c.sec_window_days or 0) for c in self.ev.cells) if self.ev.cells else 7
            ready = date.fromisoformat(self.req["decision_deadline"]) + timedelta(days=1 + window + 3)
            out.update(estimated_result_date=ready.isoformat(), fits_deadline=ready.isoformat() <= str(result_needed_by))
        self.feasibility = out
        return out


def investigate(store, llm, ev: CaseEvidence, spec: RequestSpec, plan, left, facts: dict, trace: list):
    """Run the bounded loop. Returns (composition or None, chosen plan, left, toolbox)."""
    tools = Toolbox(store, llm, ev, spec, plan, left)
    tools.feasibility = facts.get("test_feasibility") or {}
    sheet = json.dumps(_compact(facts), ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))
    trace.append({"step": "fact_sheet", "sheet": sheet})
    history: list[str] = []
    for rnd in range(1, MAX_ROUNDS + 1):
        last = rnd == MAX_ROUNDS
        parts = ["Fact sheet (JSON):\n" + sheet]
        if history:
            parts.append("Investigation so far:\n" + "\n".join(history))
        parts.append("This is the last round: return final now with tool_calls empty." if last else
                     f"Round {rnd} of {MAX_ROUNDS}: call tools for missing evidence, or finish if you have enough.")
        step = llm.generate("agent", SYSTEM, parts, AgentStep, case_id=ev.req["case_id"])
        if step is None:
            trace.append({"step": "agent", "round": rnd, "status": "llm unavailable"})
            return None, plan, left, tools
        calls = [] if last else step.tool_calls[:MAX_CALLS_PER_ROUND]
        trace.append({"step": "agent", "round": rnd, "notes": step.notes[:400],
                      "tool_calls": [c.model_dump() for c in calls], "finished": step.final is not None and not calls})
        if step.final is not None and not calls:
            if step.use_plan == "last_allocate" and tools.last_allocate:
                p, l, cert, _, excl = tools.last_allocate
                trace.append({"step": "agent", "plan_choice": "last_allocate", "excluded": excl, "certificate": cert})
                return step.final, p, l, tools
            return step.final, plan, left, tools
        for call in calls:
            result = tools.run(call)
            text = json.dumps(_compact(result), ensure_ascii=False, default=str, separators=(",", ":"))
            history.append(f"[round {rnd}] {call.name}({json.dumps(call.args, ensure_ascii=False)}) -> {text[:1800]}")
            trace.append({"step": "tool_result", "round": rnd, "name": call.name, "args": call.args,
                          "result": text[:1800]})
        if not calls:
            history.append(f"[round {rnd}] no tools called and no final answer")
    # Round limit reached without a final answer: one finish-only call whose schema requires the write-up.
    parts = ["Fact sheet (JSON):\n" + sheet, "Investigation so far:\n" + "\n".join(history),
             "The investigation is over. Write the final answer now from the evidence above."]
    done = llm.generate("agent_finish", SYSTEM, parts, FinalStep, case_id=ev.req["case_id"])
    trace.append({"step": "agent", "round": MAX_ROUNDS + 1, "notes": "finish-only call after the round limit",
                  "tool_calls": [], "finished": done is not None})
    if done is None:
        return None, plan, left, tools
    if done.use_plan == "last_allocate" and tools.last_allocate:
        p, l, cert, _, excl = tools.last_allocate
        trace.append({"step": "agent", "plan_choice": "last_allocate", "excluded": excl, "certificate": cert})
        return done.final, p, l, tools
    return done.final, plan, left, tools
