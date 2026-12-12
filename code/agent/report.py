"""Deterministic assembly of the output fields, plus template wording used when no model text exists.

All numbers in the output come from here. The Gemini composer may only replace prose fields.
"""
from __future__ import annotations

import re
from datetime import date

from .allocator import Funding, gate
from .evidence import CaseEvidence, Cell
from .spec import RequestSpec


def num(x: float | None, nd: int = 2):
    """Round for output; whole numbers become ints."""
    if x is None:
        return None
    r = round(float(x), nd)
    return int(r) if r == int(r) else r


def human(name: str) -> str:
    return name.replace("_", " ")


def short_date(iso: str | None) -> str:
    if not iso:
        return "an unknown date"
    d = date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}"


def mmss(ms: int) -> str:
    s = int(round(ms / 1000))
    return f"{s // 60:02d}:{s % 60:02d}"


# ---- allocations and metrics --------------------------------------------------------------------
def allocations_json(plan: list[Funding]) -> list[dict]:
    return [{"ad_variant_id": f.cell.ad, "scope": {"scope_id": f.cell.scope}, "allocation_usd": num(f.usd)}
            for f in plan]


def primary_metric(cell: Cell, ev: CaseEvidence, spec: RequestSpec) -> dict:
    obj = ev.req["objective"]
    status = cell.outcome_status
    if obj == "net_value":
        value = spec.unit_values.get(cell.ad)
        if value is None and ev.req.get("outcome_value_usd"):
            value = float(ev.req["outcome_value_usd"])
        incentive = float(ev.req["incentive_cost_usd"]) if ev.req.get("incentive_cost_usd") else 0.0
        v = (cell.outcomes * (value - incentive) - cell.spend) if (status == "confirmed" and value is not None
                                                                     and cell.outcomes is not None) else None
        return {"name": "net_value", "unit": "USD", "value": num(v), "status": status if v is not None else
                ("unavailable" if status == "confirmed" else status)}
    if obj == "max_confirmed_outcomes":
        return {"name": "max_confirmed_outcomes", "unit": "count",
                "value": cell.outcomes if status == "confirmed" else None, "status": status}
    v = cell.cpo
    return {"name": "cost_per_outcome", "unit": "USD", "value": num(v),
            "status": status if (v is not None or status != "confirmed") else "unavailable"}


def secondary_metric(cell: Cell, ev: CaseEvidence) -> dict:
    out = {"name": ev.req["secondary_metric"], "unit": "percent", "value": num(cell.rate),
           "status": cell.sec_status, "limit": num(ev.limit), "operator": ev.operator,
           "meets_limit": cell.meets_limit}
    if cell.sec_status == "confirmed":
        out["numerator"], out["denominator"] = cell.sec_num, cell.sec_den
    return out


def decision_metrics_json(ev: CaseEvidence, spec: RequestSpec) -> list[dict]:
    rows = []
    for c in ev.cells:
        if c.ad_source != "campaign" or c.eligible != 1:
            continue
        rows.append({"ad_variant_id": c.ad, "scope": {"scope_id": c.scope}, "spend_usd": num(c.spend),
                     "qualifying_outcomes": c.outcomes if c.outcome_status == "confirmed" else None,
                     "primary": primary_metric(c, ev, spec), "secondary": secondary_metric(c, ev)})
    return rows


# ---- A/B comparisons ----------------------------------------------------------------------------
def _split_fixed(text: str) -> list[str]:
    m = re.search(r"Both arms shared ([^.]+)\.", text or "")
    if not m:
        return []
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", m.group(1))
    return [p.strip() for p in parts if p.strip()]


def _changed(text: str) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=\.)\s+", text or "") if s.strip()]
    return sentences[-1].rstrip(".") if sentences else ""


def arm_results(store, ev: CaseEvidence, comparison_id: str) -> list[dict]:
    """Pool each arm's deliveries using the same snapshot rules as the evidence builder."""
    from .evidence import assignment_quality, select_outcome, visible
    arms: dict[str, list[dict]] = {}
    for row in ev.ab_tests[comparison_id]:
        arms.setdefault(row["arm_id"], []).append(row)
    out = []
    for arm_id, rows in sorted(arms.items()):
        res = {"arm_id": arm_id, "deliveries": [], "excluded": [], "spend": 0.0, "outcomes": 0, "num": 0,
               "den": 0, "status": "confirmed", "sec_status": "confirmed", "ads": set(), "sources": []}
        for row in sorted(rows, key=lambda r: r["delivery_id"]):
            did = row["delivery_id"]
            if assignment_quality(row["assignment_method"]) == "tainted" and \
                    row["assignment_method"].lower().startswith(("refill", "second")):
                res["excluded"].append(did)
                continue
            d = store.delivery_by_id[did]
            res["deliveries"].append(did)
            res["ads"].add(d["ad_id"])
            res["spend"] += d["spend_usd"]
            o, _ = select_outcome(store.outcomes_by.get((did, ev.req["success_event"]), []), ev.req["as_of"])
            if o is None or o["count"] is None:
                res["status"] = "pending" if o is not None else "unavailable"
            else:
                res["outcomes"] += o["count"]
                res["sources"].append(o["report_id"])
            q = visible(store.secondary_by.get((did, ev.req["secondary_metric"]), []), ev.req["as_of"])
            q = max(q, key=lambda r: r["reported_on"]) if q else None
            if q is None or q["numerator"] is None:
                res["sec_status"] = "pending" if q is not None else "unavailable"
            else:
                res["num"] += q["numerator"]
                res["den"] += q["denominator"]
                res["sources"].append(q["report_id"])
        res["cpo"] = res["spend"] / res["outcomes"] if res["status"] == "confirmed" and res["outcomes"] else None
        res["rate"] = 100.0 * res["num"] / res["den"] if res["sec_status"] == "confirmed" and res["den"] else None
        res["meets"] = ev.passes(res["rate"]) if res["rate"] is not None else None
        res["ads"] = sorted(res["ads"])
        out.append(res)
    return out


def analyzed_comparisons(store, ev: CaseEvidence) -> list[dict]:
    out = []
    for cid, rows in ev.ab_tests.items():
        arms = arm_results(store, ev, cid)
        treat = next((r for r in rows if r["arm_id"] != "arm_01"), rows[0])
        parts = []
        for a in arms:
            label = f"{a['arm_id']} ({', '.join(a['ads'])})"
            if a["cpo"] is None:
                parts.append(f"{label} primary result {a['status']}")
                continue
            sec = (f"{num(a['rate'])}% {human(ev.req['secondary_metric'])} ({a['num']} of {a['den']}), "
                   f"{'meets' if a['meets'] else 'misses'} the {ev.operator} {num(ev.limit)}% limit"
                   if a["rate"] is not None else f"{human(ev.req['secondary_metric'])} {a['sec_status']}")
            pooled = f", pooled from {len(a['deliveries'])} deliveries" if len(a["deliveries"]) > 1 else ""
            excl = f", excluded {', '.join(a['excluded'])}" if a["excluded"] else ""
            parts.append(f"{label}: ${num(a['spend'])} spend, {a['outcomes']} qualifying outcomes, "
                         f"${num(a['cpo'])} per outcome{pooled}{excl}; {sec}")
        out.append({"status": "analyzed", "comparison_id": cid, "arms": [a["arm_id"] for a in arms],
                    "varied": [_changed(treat["changed_element"])] if _changed(treat["changed_element"]) else [],
                    "held_fixed": _split_fixed(treat["held_fixed"]),
                    "finding": ". ".join(parts) + ".",
                    "_arms": arms})
    return out


# ---- creative -----------------------------------------------------------------------------------
def best_segment(ev: CaseEvidence, candidates: list[Cell]) -> dict | None:
    """Segment with the most CTA clicks per 100 playbacks that is not already the opening."""
    best = None
    for c in candidates:
        for did in c.deliveries:
            segs = ev.segments.get(did, [])
            if len(segs) < 2:
                continue
            opening = segs[0]
            for s in segs[1:]:
                rate = 100.0 * s["cta_clicks"] / s["playbacks_at_start"] if s["playbacks_at_start"] else 0
                open_rate = 100.0 * opening["cta_clicks"] / opening["playbacks_at_start"] if opening["playbacks_at_start"] else 0
                if rate > open_rate and (best is None or rate > best["rate"]):
                    best = {"cell": c, "delivery": did, "segment": s, "opening": opening, "rate": rate,
                            "open_rate": open_rate}
    return best


# ---- evidence references ------------------------------------------------------------------------
def discussed_cells(ev: CaseEvidence, plan: list[Funding]) -> list[Cell]:
    """Funded cells plus the ones an analyst must explain: cheaper but failing, pending rivals."""
    funded = {f.cell.key for f in plan}
    worst = max((f.cell.cpo for f in plan if f.cell.cpo), default=None)
    out = []
    for c in ev.cells:
        if c.ad_source != "campaign":
            continue
        if c.key in funded:
            out.append(c)
        elif c.eligible == 1 and worst is not None and c.cpo is not None and c.cpo < worst and c.meets_limit is False:
            out.append(c)
        elif c.eligible == 1 and c.sec_status == "pending" and c.cpo is not None and (worst is None or c.cpo < worst):
            out.append(c)
    return out


def evidence_refs(ev: CaseEvidence, spec: RequestSpec, plan: list[Funding], comparisons: list[dict],
                  extra: list[dict], store_deliveries: dict) -> list[dict]:
    req = ev.req
    goal = {"cost_per_outcome": "Lower cost per", "net_value": "Maximize net value from",
            "max_confirmed_outcomes": "Maximize confirmed results for"}[req["objective"]]
    refs = [{"source_id": req["case_id"],
             "detail": f"{goal} {human(req['success_event'])}. The budget is ${num(float(req['budget_usd']))} "
                       f"and the evidence cutoff is {short_date(req['as_of'])}. Secondary limit: "
                       f"{human(req['secondary_metric'])} {req['secondary_operator']} {num(ev.limit)}%."}]
    seen = {req["case_id"]}

    def add(sid: str, detail: str):
        if sid and sid not in seen:
            seen.add(sid)
            refs.append({"source_id": sid, "detail": detail})

    for s in ev.scopes:
        if s["eligible"] == 1:
            cap = f"Spend cap ${num(s['max_spend_usd'])}." if s["max_spend_usd"] is not None else "No spend cap recorded."
            add(s["scope_id"], f"Eligible placement in {s['region']}. {cap}")
        else:
            add(s["scope_id"], f"{s['region']} placement is not eligible for this booking.")
    for c in ev.cells:
        if c.ad_source != "campaign" or c.eligible != 1:
            continue
        for rid in c.outcome_reports:
            if c.outcome_status == "pending":
                add(rid, f"{c.region} qualifying outcomes for {c.ad} are pending. Expected {short_date(c.outcome_settles_on)}.")
            else:
                add(rid, f"{c.region} qualifying outcome report for {c.ad}: {c.outcomes} outcomes on ${num(c.spend)} spend.")
        for rid in c.superseded_reports:
            add(rid, f"Superseded {c.region} snapshot for {c.ad}; a more authoritative report replaces it.")
        for rid in c.secondary_reports:
            if c.sec_status == "pending":
                add(rid, f"{human(req['secondary_metric']).capitalize()} for {c.ad} in {c.region} is pending. "
                         f"Expected {short_date(c.sec_settles_on)}.")
            elif c.sec_status == "confirmed":
                add(rid, f"{human(req['secondary_metric']).capitalize()} for {c.ad} in {c.region} was "
                         f"{c.sec_num} of {c.sec_den} over {c.sec_window_days} days.")
        if c.limit_id:
            add(c.limit_id, f"Ad cap ${num(c.ad_cap)} for {c.ad} in {c.region}: {c.limit_reason}")
    for c in discussed_cells(ev, plan):
        for did in c.deliveries:
            d = store_deliveries[did]
            add(did, f"{c.ad} ran in {c.region} on {short_date(d['delivery_date'])}. ${num(d['spend_usd'])} spent, "
                     f"{d['impressions']:,} impressions, {d['clicks']:,} clicks.")
    if spec.wants_creative or spec.wants_peer:
        for f in plan:
            add(f.cell.ad, f"{f.cell.ad} ad copy, CTA and linked creative used for the creative recommendation.")
        for a in ev.peer_ads if spec.wants_peer else []:
            add(a["ad_id"], f"{a['brand']} peer ad copy and creative; benchmark only if goal, audience and window match.")
    for comp in comparisons:
        if comp.get("comparison_id"):
            add(comp["comparison_id"], "Completed comparison visible at the cutoff; arms and results in comparisons_json.")
    for e in extra:
        add(e["source_id"], e["detail"])
    return refs


# ---- template wording (used offline or when the model output is rejected) ------------------------
def template_rationale(ev: CaseEvidence, spec: RequestSpec, plan: list[Funding], left: float) -> str:
    if not plan:
        reasons = sorted({gate(c, spec) for c in ev.cells if c.ad_source == "campaign"} - {None})
        return (f"No placement can be funded today: {'; '.join(reasons) or 'no eligible evidence'}. "
                f"Keep the ${num(float(ev.req['budget_usd']))} unallocated until a qualifying result settles.")
    parts = []
    for f in plan:
        rate = f"{num(f.cell.rate)}%" if f.cell.rate is not None else "n/a"
        parts.append(f"{f.cell.ad} in {f.cell.region} gets ${num(f.usd)} (${num(f.cell.cpo)} per outcome, "
                     f"{rate} {human(ev.req['secondary_metric'])}, stopped by {f.stopped_by or 'its cap'})")
    failing = [c for c in ev.cells if c.ad_source == "campaign" and c.eligible == 1 and c.meets_limit is False]
    tail = (f" Cheaper options that miss the {num(ev.limit)}% limit are excluded: "
            f"{', '.join(sorted({c.ad for c in failing}))}." if failing else "")
    return "; ".join(parts) + f". ${num(left)} stays unallocated." + tail
