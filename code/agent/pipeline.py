"""Per-request pipeline: bounded investigation loop, allocation, wording and validation."""
from __future__ import annotations

import json
from datetime import date, timedelta

from . import report
from .allocator import allocate, gate
from .data import Store
from .evidence import build
from .analyst import investigate
from .llm import LLMClient
from .spec import RequestSpec

MAX_ROUNDS = 3
COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


class AgentIncomplete(RuntimeError):
    """The LLM analyst did not finish a case (no final answer, or invalid output twice)."""


def _plan_key(plan) -> list:
    return sorted((f.cell.ad, f.cell.scope, f.usd) for f in plan)


def tool_hints(store: Store, ev) -> dict:
    """Where extra evidence exists, so the analyst can decide which tools are worth calling."""
    as_of = ev.req["as_of"]
    return {
        "completed_comparisons": sorted(ev.ab_tests),
        "video_segments_for_ads": sorted({c.ad for c in ev.cells for d in c.deliveries if ev.segments.get(d)}),
        "ads_with_media": sorted({c.ad for c in ev.cells if store.ads[c.ad]["media_path"] and c.ad_source == "campaign"}),
        "peer_ads": [a["ad_id"] for a in ev.peer_ads],
        "cells_with_superseded_snapshots": sorted({f"{c.ad}/{c.scope}" for c in ev.cells if c.superseded_reports}),
        "cells_with_several_ad_limit_versions": sorted({f"{c.ad}/{c.scope}" for c in ev.cells
            if len([r for r in store.limits_by.get((c.scope, c.ad), []) if r["reported_on"] <= as_of]) > 1}),
        "cells_with_pending_results": sorted({f"{c.ad}/{c.scope}" for c in ev.cells
            if "pending" in (c.outcome_status, c.sec_status)}),
    }


def baseline(store: Store, req: dict, trace: list) -> tuple:
    """Deterministic baseline: cutoff-filtered evidence, rule-extracted constraints, certified plan."""
    from .spec import extract_rules
    ev = build(store, req)
    spec = extract_rules(req)
    peer_brands = {a["brand"].lower() for a in ev.peer_ads}
    if any(b and b in req["question"].lower() for b in peer_brands):   # data-driven, no hardcoded names
        spec.wants_peer = True
    plan, left, cert = allocate(ev, spec)
    trace.append({"round": 0, "step": "baseline", "plan": _plan_key(plan), "certificate": cert,
                  "evidence_notes": ev.notes})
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


def fix_source(rec: dict, store: Store, ev, seg: dict | None) -> dict:
    """Map a fact-sheet section name used as source_id to the record it came from."""
    import re
    sid = rec.get("source_id") or ""
    known = sid in store.ads or sid in store.delivery_by_id or sid in store.scope_by_id or \
        any(sid == s["segment_report_id"] for segs in ev.segments.values() for s in segs) or sid in ev.ab_tests
    if known:
        return rec
    text = " ".join(str(rec.get(k) or "") for k in ("reference", "proposed_change", "reason"))
    if sid in ("creative_observations", "best_video_segment") and seg:
        rec["source_id"] = seg["segment_id"]
    elif sid == "peer_ads" and ev.peer_ads:
        named = [a["ad_id"] for a in ev.peer_ads if a["ad_id"] in text or a["brand"].lower() in text.lower()]
        rec["source_id"] = named[0] if named else ev.peer_ads[0]["ad_id"]
    elif rec.get("ad_variant_id") in store.ads:
        rec["source_id"] = rec["ad_variant_id"]
    else:
        ids = re.findall(r"ad_\d+", text)
        rec["source_id"] = ids[0] if ids else None
    return rec


PRIMARY_WORDS = {"cost_per_outcome": "cost per", "net_value": "net value", "max_confirmed_outcomes": "confirmed"}


def guard_rule(rule: str, req: dict) -> str:
    """Make sure a proposed test's decision rule names the primary metric and the secondary limit."""
    import re
    rule = rule.strip().rstrip(".")
    limit = report.num(float(req["secondary_limit_pct"]))
    needs_limit = not re.search(rf"\b{re.escape(str(limit))}\s*%", rule)
    needs_primary = PRIMARY_WORDS[req["objective"]] not in rule.lower()
    if needs_primary:
        metric = {"cost_per_outcome": f"lower cost per {report.human(req['success_event'])}",
                  "net_value": "higher net value per dollar",
                  "max_confirmed_outcomes": f"more confirmed {report.human(req['success_event'])} outcomes"}[req["objective"]]
        rule += f"; the winning arm must show {metric}"
    if needs_limit:
        rule += (f"; {report.human(req['secondary_metric'])} must stay {req['secondary_operator']} {limit}% "
                 "after both arms settle")
    return rule + "."


def derived_values(ev, plan, left) -> dict:
    """Figures analysts quote that are arithmetic on the evidence; computed here so the writer never does math."""
    import math
    out = {"total_allocated_usd": report.num(sum(f.usd for f in plan)), "unallocated_usd": report.num(left),
           "per_cell": []}
    for c in ev.cells:
        if c.ad_source != "campaign" or c.eligible != 1:
            continue
        d = {"ad": c.ad, "scope": c.scope}
        if c.cpo:
            d["outcomes_per_100_usd"] = report.num(100.0 * c.outcomes / c.spend)
        if c.rate is not None:
            gap = (ev.limit - c.rate) if ev.operator == "<=" else (c.rate - ev.limit)
            d["limit_cushion_pct_points"] = report.num(gap)  # negative = misses the limit by this much
            if ev.operator == "<=" and c.sec_den:
                d["max_failures_within_limit"] = math.floor(ev.limit * c.sec_den / 100 + 1e-9)
                d["rate_with_one_more_failure_pct"] = report.num(100.0 * (c.sec_num + 1) / c.sec_den)
            elif c.sec_den:
                d["min_successes_for_floor"] = math.ceil(ev.limit * c.sec_den / 100 - 1e-9)
                d["rate_with_one_fewer_success_pct"] = report.num(100.0 * (c.sec_num - 1) / c.sec_den)
        if len(d) > 2:
            out["per_cell"].append(d)
    return out


def facts_for(ev, spec, plan, left, comparisons, seg, observations) -> dict:
    cells = []
    funded = {f.cell.key for f in plan}
    for c in ev.cells:
        if c.ad_source != "campaign":
            continue
        if c.eligible != 1 and not (c.cpo and plan and c.cpo < min(f.cell.cpo for f in plan)):
            # Ineligible scopes matter only when they look better than what was funded (the trap to explain).
            cells.append({"ad": c.ad, "scope": c.scope, "region": c.region, "eligible": False,
                          "blocked_because": gate(c, spec)})
            continue
        cells.append({"ad": c.ad, "scope": c.scope, "region": c.region, "eligible": c.eligible == 1,
                      "funded": c.key in funded,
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
        "ad_copy": {},
        "peer_ads": [{"ad_id": a["ad_id"], "brand": a["brand"], "copy": a["ad_copy"], "cta": a["cta"]}
                     for a in ev.peer_ads] if spec.wants_peer else [],
        "stress_tests": stress,
        "derived": derived_values(ev, plan, left),
        "test_feasibility": _test_feasibility(ev, spec, plan, left),
    }


def run_case(store: Store, llm: LLMClient, req: dict) -> tuple[dict, list]:
    trace: list = []
    ev, spec, plan, left, cert = baseline(store, req, trace)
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
    trace.append({"step": "probes", "creative": bool(seg or observations), "comparisons": len(comparisons)})

    facts = facts_for(ev, spec, plan, left, comparisons, seg, observations)
    # Copy only for ads the write-up may discuss: funded, eligible candidates, or named in the question.
    relevant = {c.ad for c in ev.cells if c.ad_source == "campaign" and c.eligible == 1} | set(spec.named_ads)
    for ad in sorted(relevant & set(store.ads)):
        facts["ad_copy"][ad] = {"copy": store.ads[ad]["ad_copy"], "cta": store.ads[ad]["cta"]}
    facts["available_tools_hint"] = tool_hints(store, ev)
    trace.append({"step": "tool_hints", "hints": facts["available_tools_hint"]})
    composition, plan, left, tools = investigate(store, llm, ev, spec, plan, left, facts, trace)
    if composition is None and llm.mode != "offline":
        # No silent substitution: a case the agent did not finish fails visibly and is rerun later.
        raise AgentIncomplete(f"{req['case_id']}: the analyst did not return a final answer within the round limit")
    observations = tools.observations
    extra_refs += tools.extra_refs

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
    feas = tools.feasibility or facts["test_feasibility"]
    if composition:
        for t in composition.proposed_tests:
            comparisons_out.append({"status": "proposed", "comparison_id": None, "arms": t.arms,
                                    "varied": t.varied, "held_fixed": t.held_fixed,
                                    "decision_rule": guard_rule(t.decision_rule, req), **feas})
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
        creative_out = [fix_source(c.model_dump(), store, ev, seg) for c in composition.creative]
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
    trace.append({"step": "validate", "problems": problems, "composed_by": "agent" if composition else "template"})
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
