"""Per-request pipeline: bounded investigation loop, allocation, wording and validation."""
from __future__ import annotations

import json
from datetime import date, timedelta

from . import report
from .allocator import allocate, gate
from .data import Store
from .evidence import build
from .language import compose, interpret, observe
from .llm import GeminiClient
from .spec import RequestSpec

MAX_ROUNDS = 3
COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


def _plan_key(plan) -> list:
    return sorted((f.cell.ad, f.cell.scope, f.usd) for f in plan)


def investigate(store: Store, llm: GeminiClient, req: dict, trace: list) -> tuple:
    """Round 0: rules-only spec. Round 1+: model reading of the question; re-plan only if it changes constraints."""
    from .spec import extract_rules
    ev = build(store, req)
    spec = extract_rules(req)
    plan, left, cert = allocate(ev, spec)
    trace.append({"round": 0, "step": "baseline", "plan": _plan_key(plan), "certificate": cert,
                  "evidence_notes": ev.notes})
    spec2, notes = interpret(llm, req)
    trace.append({"round": 1, "step": "interpret", "notes": notes, "spec": spec2.model_dump()})
    changed = (spec2.min_outcomes, spec2.unit_values, [s.model_dump() for s in spec2.shared_caps]) != \
              (spec.min_outcomes, spec.unit_values, [s.model_dump() for s in spec.shared_caps])
    spec = spec2
    if changed:
        plan, left, cert = allocate(ev, spec)
        trace.append({"round": 1, "step": "re-plan", "reason": "question constraints changed",
                      "plan": _plan_key(plan), "certificate": cert})
    return ev, spec, plan, left, cert


def _test_feasibility(ev, spec: RequestSpec, plan, left: float) -> dict:
    tp = spec.test_pricing
    if not tp or tp.per_arm_usd is None:
        return {}
    cost = 2 * tp.per_arm_usd + (tp.one_time_fee_usd or 0)
    out = {"estimated_cost_usd": report.num(cost), "available_for_test_usd": report.num(left),
           "fits_budget": left + 1e-9 >= cost}
    if tp.result_needed_by:
        # Both arms run from the decision deadline; the result settles after the secondary
        # metric's review window plus a reporting lag observed in the data (~3 days).
        window = max((c.sec_window_days or 0) for c in ev.cells) if ev.cells else 7
        ready = date.fromisoformat(ev.req["decision_deadline"]) + timedelta(days=1 + window + 3)
        out["fits_deadline"] = ready.isoformat() <= tp.result_needed_by
        out["estimated_result_date"] = ready.isoformat()
    return out


def facts_for(ev, spec, plan, left, comparisons, seg, observations) -> dict:
    cells = []
    for c in ev.cells:
        if c.ad_source != "campaign":
            continue
        cells.append({"ad": c.ad, "scope": c.scope, "region": c.region, "eligible": c.eligible == 1,
                      "spend_usd": report.num(c.spend), "outcomes": c.outcomes, "outcome_status": c.outcome_status,
                      "cost_per_outcome": report.num(c.cpo), "secondary_rate_pct": report.num(c.rate),
                      "secondary_counts": [c.sec_num, c.sec_den], "secondary_status": c.sec_status,
                      "secondary_expected": c.sec_settles_on, "meets_limit": c.meets_limit,
                      "scope_cap": c.scope_cap, "ad_cap": c.ad_cap, "blocked_because": gate(c, spec)})
    stress = []
    if spec.stress_extra_failures:
        k = spec.stress_extra_failures
        for f in plan:
            c = f.cell
            if c.sec_den:
                new = 100.0 * ((c.sec_num + k) if ev.operator == "<=" else (c.sec_num - k)) / c.sec_den
                stress.append({"ad": c.ad, "scope": c.scope, "extra_failures": k, "rate_pct": report.num(new),
                               "still_meets_limit": ev.passes(new)})
    return {
        "request": {k: ev.req[k] for k in ("case_id", "question", "as_of", "decision_deadline", "budget_usd",
                                          "objective", "success_event", "secondary_metric",
                                          "secondary_operator", "secondary_limit_pct")},
        "asks": spec.asks,
        "plan": [{"ad": f.cell.ad, "scope": f.cell.scope, "region": f.cell.region, "usd": report.num(f.usd),
                  "limited_by": f.stopped_by} for f in plan],
        "unallocated_usd": report.num(left),
        "candidates": cells,
        "completed_comparisons": [{k: v for k, v in c.items() if k != "_arms"} for c in comparisons],
        "best_video_segment": seg,
        "creative_observations": observations,
        "ad_copy": {c.ad: {"copy": None} for c in ev.cells},
        "peer_ads": [{"ad_id": a["ad_id"], "brand": a["brand"], "copy": a["ad_copy"], "cta": a["cta"]}
                     for a in ev.peer_ads] if spec.wants_peer else [],
        "stress_tests": stress,
        "test_feasibility": _test_feasibility(ev, spec, plan, left),
    }


def run_case(store: Store, llm: GeminiClient, req: dict) -> tuple[dict, list]:
    trace: list = []
    ev, spec, plan, left, cert = investigate(store, llm, req, trace)
    comparisons = report.analyzed_comparisons(store, ev)

    # Creative probe: only when the question asks about creative content.
    seg = None
    observations = []
    extra_refs = []
    if spec.wants_creative:
        funded = [f.cell for f in plan] or [c for c in ev.cells if c.ad_source == "campaign" and c.eligible == 1]
        best = report.best_segment(ev, funded)
        if best:
            s, o = best["segment"], best["opening"]
            seg = {"ad": best["cell"].ad, "delivery": best["delivery"], "segment_id": s["segment_report_id"],
                   "window": f"{report.mmss(s['segment_start_ms'])}–{report.mmss(s['segment_end_ms'])}",
                   "cta_clicks_per_100_playbacks": report.num(best["rate"]),
                   "opening_window": f"{report.mmss(o['segment_start_ms'])}–{report.mmss(o['segment_end_ms'])}",
                   "opening_cta_clicks_per_100_playbacks": report.num(best["open_rate"])}
            extra_refs.append({"source_id": s["segment_report_id"],
                               "detail": f"{seg['window']}: {s['cta_clicks']} CTA clicks from "
                                         f"{s['playbacks_at_start']} playbacks ({seg['cta_clicks_per_100_playbacks']} per 100)."})
            extra_refs.append({"source_id": o["segment_report_id"],
                               "detail": f"Opening {seg['opening_window']}: {o['cta_clicks']} CTA clicks from "
                                         f"{o['playbacks_at_start']} playbacks."})
            media = store.ads[best["cell"].ad]["media_path"]
            obs = observe(llm, media, req["case_id"], s["segment_start_ms"], s["segment_end_ms"]) if media else None
            if obs:
                observations.append({"ad": best["cell"].ad, "window": seg["window"], **obs.model_dump()})
        for f in plan[:2]:
            ad = store.ads[f.cell.ad]
            if ad["media_path"] and not ad["media_path"].endswith(".mp4"):
                obs = observe(llm, ad["media_path"], req["case_id"])
                if obs:
                    observations.append({"ad": f.cell.ad, "window": "still image", **obs.model_dump()})
    trace.append({"step": "probes", "creative": bool(seg or observations), "comparisons": len(comparisons)})

    facts = facts_for(ev, spec, plan, left, comparisons, seg, observations)
    for c in ev.cells:
        facts["ad_copy"][c.ad] = {"copy": store.ads[c.ad]["ad_copy"], "cta": store.ads[c.ad]["cta"]}
    composition = compose(llm, req["case_id"], facts)

    comparisons_out = []
    for comp in comparisons:
        row = {k: v for k, v in comp.items() if k != "_arms"}
        # Computed per-arm results so the finding can be checked (output_json.md: include spend and
        # qualifying outcomes, or the counts behind a rate, when needed to check the result).
        row["arm_results"] = [{
            "arm_id": a["arm_id"], "ad_ids": a["ads"], "deliveries": a["deliveries"],
            "excluded_deliveries": a["excluded"], "spend_usd": report.num(a["spend"]),
            "qualifying_outcomes": a["outcomes"] if a["status"] == "confirmed" else None,
            "primary_status": a["status"], "cost_per_outcome": report.num(a["cpo"]),
            "secondary_numerator": a["num"] if a["sec_status"] == "confirmed" else None,
            "secondary_denominator": a["den"] if a["sec_status"] == "confirmed" else None,
            "secondary_rate_pct": report.num(a["rate"]), "secondary_status": a["sec_status"],
            "meets_limit": a["meets"]} for a in comp["_arms"]]
        if composition:
            text = next((a for a in composition.analyzed if a.comparison_id == comp["comparison_id"]), None)
            if text:
                row.update(varied=text.varied or row["varied"], held_fixed=text.held_fixed or row["held_fixed"],
                           finding=text.finding)
        comparisons_out.append(row)
    feas = facts["test_feasibility"]
    if composition:
        for t in composition.proposed_tests:
            comparisons_out.append({"status": "proposed", "comparison_id": None, "arms": t.arms,
                                    "varied": t.varied, "held_fixed": t.held_fixed,
                                    "decision_rule": t.decision_rule, **feas})
    elif seg or feas:
        comparisons_out.append({
            "status": "proposed", "comparison_id": None,
            "arms": ["current version", f"version opening with {seg['window']}" if seg else "edited version"],
            "varied": ["opening scene" if seg else "the creative element under test"],
            "held_fixed": ["audience", "placement", "copy", "CTA", "offer", "spend per arm"],
            "decision_rule": f"Switch if the edit lowers cost per {report.human(req['success_event'])} and "
                             f"{report.human(req['secondary_metric'])} stays {req['secondary_operator']} "
                             f"{report.num(float(req['secondary_limit_pct']))}% after both arms settle.",
            **feas})

    creative_out = []
    if composition:
        creative_out = [c.model_dump() for c in composition.creative]
    elif seg:
        creative_out = [{"ad_variant_id": seg["ad"], "element": "video opening", "reference": seg["window"],
                         "proposed_change": f"Test a cut that opens with the {seg['window']} scene.",
                         "reason": f"That segment drew {seg['cta_clicks_per_100_playbacks']} CTA clicks per 100 "
                                   f"playbacks versus {seg['opening_cta_clicks_per_100_playbacks']} for the opening.",
                         "source_id": seg["segment_id"]}]

    rationale = composition.rationale if composition else report.template_rationale(ev, spec, plan, left)
    row = {
        "case_id": req["case_id"],
        "allocations_json": report.allocations_json(plan),
        "unallocated_budget_usd": report.num(left),
        "decision_metrics_json": report.decision_metrics_json(ev, spec),
        "creative_recommendations_json": creative_out,
        "comparisons_json": comparisons_out,
        "evidence_refs_json": report.evidence_refs(ev, spec, plan, comparisons, extra_refs, store.delivery_by_id),
        "rationale": rationale,
    }
    problems = validate(store, ev, spec, row)
    trace.append({"step": "validate", "problems": problems, "composed_by": "gemini" if composition else "template"})
    return row, trace


def validate(store: Store, ev, spec, row: dict) -> list[str]:
    """Deterministic checks on the finished row. Problems are traced; numbers come from code."""
    problems = []
    budget = float(ev.req["budget_usd"])
    total = sum(a["allocation_usd"] for a in row["allocations_json"])
    if abs(total + row["unallocated_budget_usd"] - budget) > 0.01:
        problems.append(f"allocations {total} + unallocated {row['unallocated_budget_usd']} != budget {budget}")
    by_scope: dict = {}
    cells = {c.key: c for c in ev.cells}
    for a in row["allocations_json"]:
        c = cells.get((a["ad_variant_id"], a["scope"]["scope_id"]))
        if c is None or gate(c, spec) is not None:
            problems.append(f"{a['ad_variant_id']}/{a['scope']['scope_id']} is not fundable")
            continue
        if c.ad_cap is not None and a["allocation_usd"] > c.ad_cap + 0.01:
            problems.append(f"{c.ad} exceeds ad cap")
        by_scope[c.scope] = by_scope.get(c.scope, 0) + a["allocation_usd"]
    for s, v in by_scope.items():
        cap = store.scope_by_id[s]["max_spend_usd"]
        if v > cap + 0.01:
            problems.append(f"{s} exceeds scope cap")
    known = set(store.scope_by_id) | set(store.delivery_by_id) | {r["report_id"] for r in store.outcomes} | \
        {r["report_id"] for r in store.secondary} | {r["limit_id"] for r in store.limits} | \
        {r["comparison_id"] for r in store.ab_tests} | {r["segment_report_id"] for r in store.segments} | \
        set(store.ads) | {ev.req["case_id"]}
    for ref in row["evidence_refs_json"]:
        if ref["source_id"] not in known:
            problems.append(f"unknown source_id {ref['source_id']}")
    for rec in row["creative_recommendations_json"]:
        if rec.get("source_id") and rec["source_id"] not in known:
            problems.append(f"creative cites unknown {rec['source_id']}")
    for col in COLUMNS:
        if col.endswith("_json") and not all(isinstance(x, dict) for x in row[col]):
            problems.append(f"{col} is not an array of objects")
    return problems


def to_csv_row(row: dict) -> dict:
    out = {}
    for col in COLUMNS:
        v = row[col]
        out[col] = json.dumps(v, ensure_ascii=False, separators=(",", ":")) if col.endswith("_json") else v
    return out
