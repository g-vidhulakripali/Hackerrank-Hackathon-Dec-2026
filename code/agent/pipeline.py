"""Per-request pipeline: evidence at the cutoff, LLM analyst loop, executed plan, assembly and checks.

Python builds the evidence and the plan the optimizer books without client-specific constraints, the
LLM analyst investigates and states the constraints (analyst.py), Python executes them, and the row
is assembled from computed numbers plus the analyst's text. Nothing the analyst writes is edited.
"""
from __future__ import annotations

import json

from . import report
from .allocator import allocate, gate
from .analyst import investigate
from .data import Store
from .evidence import build
from .llm import LLMClient
from .spec import RequestSpec

COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


def _plan_key(plan) -> list:
    return sorted((f.cell.ad, f.cell.scope, f.usd) for f in plan)


def tool_hints(store: Store, ev) -> dict:
    """Where extra evidence exists in the data, so the analyst can decide which tools are worth calling."""
    as_of = ev.req["as_of"]
    return {
        "completed_comparisons": sorted(ev.ab_tests),
        "video_segments_for_ads": sorted({c.ad for c in ev.cells for d in c.deliveries if ev.segments.get(d)}),
        "ads_with_media": sorted({a["ad_id"] for a in store.ads.values()
                                  if a["campaign_id"] == ev.req["campaign_id"] and a["media_path"]}),
        "peer_ads": [a["ad_id"] for a in ev.peer_ads],
        "cells_with_superseded_snapshots": sorted({f"{c.ad}/{c.scope}" for c in ev.cells if c.superseded_reports}),
        "cells_with_several_ad_limit_versions": sorted({f"{c.ad}/{c.scope}" for c in ev.cells
            if len([r for r in store.limits_by.get((c.scope, c.ad), []) if r["reported_on"] <= as_of]) > 1}),
        "cells_with_pending_results": sorted({f"{c.ad}/{c.scope}" for c in ev.cells
            if "pending" in (c.outcome_status, c.sec_status)}),
    }


def baseline(store: Store, req: dict, trace: list) -> tuple:
    """Evidence at the cutoff and the optimizer's plan with no client-specific constraint."""
    ev = build(store, req)
    plan, left, cert = allocate(ev, RequestSpec())
    trace.append({"round": 0, "step": "baseline", "plan": _plan_key(plan), "certificate": cert,
                  "evidence_notes": ev.notes})
    return ev, plan, left, cert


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


def facts_for(store: Store, ev, plan, left, comparisons) -> dict:
    spec = RequestSpec()
    cells = []
    funded = {f.cell.key for f in plan}
    for c in ev.cells:
        if c.ad_source != "campaign":
            continue
        if c.eligible != 1:
            cells.append({"ad": c.ad, "scope": c.scope, "region": c.region, "eligible": False,
                          "blocked_because": gate(c, spec)})
            continue
        cells.append({"ad": c.ad, "scope": c.scope, "region": c.region, "eligible": True,
                      "funded_without_constraints": c.key in funded,
                      "spend_usd": report.num(c.spend), "outcomes": c.outcomes, "outcome_status": c.outcome_status,
                      "cost_per_outcome": report.num(c.cpo), "secondary_rate_pct": report.num(c.rate),
                      "secondary_counts": [c.sec_num, c.sec_den], "secondary_status": c.sec_status,
                      "secondary_expected": c.sec_settles_on, "meets_limit": c.meets_limit,
                      "scope_cap": c.scope_cap, "ad_cap": c.ad_cap, "blocked_because": gate(c, spec)})
    ads = {a["ad_id"]: a for a in store.ads.values() if a["campaign_id"] == ev.req["campaign_id"]}
    return {
        "request": {k: ev.req[k] for k in ("case_id", "question", "as_of", "decision_deadline", "budget_usd",
                                          "objective", "success_event", "outcome_value_usd", "incentive_cost_usd",
                                          "secondary_metric", "secondary_operator", "secondary_limit_pct")},
        "plan_without_client_constraints": [{"ad": f.cell.ad, "scope": f.cell.scope, "region": f.cell.region,
                                             "usd": report.num(f.usd), "limited_by": f.stopped_by} for f in plan],
        "unallocated_usd_without_constraints": report.num(left),
        "candidates": cells,
        "completed_comparisons": [{k: v for k, v in c.items() if k != "_arms"} for c in comparisons],
        "ads": {k: {"source": a["ad_source"], "brand": a["brand"], "copy": a["ad_copy"], "cta": a["cta"],
                    "media": a["media_path"].rsplit(".", 1)[-1] if a["media_path"] else "none"}
                for k, a in sorted(ads.items())},
        "derived": derived_values(ev, plan, left),
        "available_tools_hint": tool_hints(store, ev),
    }


def run_case(store: Store, llm: LLMClient, req: dict) -> tuple[dict, list]:
    trace: list = []
    ev, plan, left, _ = baseline(store, req, trace)
    comparisons = report.analyzed_comparisons(store, ev)
    facts = facts_for(store, ev, plan, left, comparisons)
    trace.append({"step": "tool_hints", "hints": facts["available_tools_hint"]})
    # The LLM analyst investigates, states the constraints and writes the answer; Python executes the
    # constraints. Any LLM failure raises: there is no substitute answer.
    final, spec, plan, left, tools, unresolved = investigate(store, llm, ev, plan, left, facts, trace)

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
        text = next((a for a in final.analyzed if a.comparison_id == comp["comparison_id"]), None)
        if text:
            row.update(varied=text.varied or row["varied"], held_fixed=text.held_fixed or row["held_fixed"],
                       finding=text.finding)
        comparisons_out.append(row)
    for t in final.proposed_tests:
        comparisons_out.append({"status": "proposed", "comparison_id": None, "arms": t.arms, "varied": t.varied,
                                "held_fixed": t.held_fixed, "decision_rule": t.decision_rule, **tools.feasibility})

    row = {
        "case_id": req["case_id"],
        "allocations_json": report.allocations_json(plan),
        "unallocated_budget_usd": report.num(left),
        "decision_metrics_json": report.decision_metrics_json(ev, spec),
        "creative_recommendations_json": [c.model_dump() for c in final.creative],
        "comparisons_json": comparisons_out,
        "evidence_refs_json": report.evidence_refs(ev, plan, comparisons, tools.extra_refs, store.delivery_by_id),
        "rationale": final.rationale,
    }
    problems = validate(store, ev, spec, row) + [f"analyst: {p}" for p in unresolved]
    trace.append({"step": "validate", "problems": problems, "composed_by": "agent"})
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
