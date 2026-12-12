"""Deterministic evidence builder: everything an analyst would pull for one request, as of its cutoff.

Rules (derived from the data, see code/analysis/):
- Only records reported on or before `as_of` are visible. Deliveries after `as_of` are ignored.
- Outcome snapshots: the most authoritative visible snapshot wins (signed/final/reconciled >
  plain > operational dashboard export); ties go to the latest. A visible snapshot with a null
  count is pending.
- Secondary metric: latest visible snapshot of the request's exact metric; null numerator = pending.
- Ad limits: the latest row that is reported and effective by the cutoff. Rows effective later
  ("next release", "next allocation window") do not apply today.
- Several deliveries of one ad in one scope are pooled only when their A/B assignment notes
  show clean, disjoint assignment; tainted extra deliveries are excluded and recorded.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .data import Store

HIGH_AUTHORITY = ("signed", "final", "reconciled")
LOW_AUTHORITY = ("operational dashboard", "rolling 14-day", "includes repeated")
TAINT_MARKERS = ("unlinked", "cannot be joined", "audience expansion", "never used the", "cannot clear",
                 "overlap", "repeat shoppers", "still open", "not been signed off",
                 "only households that responded", "open countertop", "legacy crm")
CLEAN_MARKERS = ("one eligible assignment per subject", "disjoint subjects", "passed deduplication",
                 "eligibility was established before randomization")


def authority(definition: str | None) -> int:
    d = (definition or "").lower()
    if any(m in d for m in LOW_AUTHORITY):
        return 0
    if any(d.startswith(m) or f". {m}" in d for m in HIGH_AUTHORITY):
        return 2
    return 1


def assignment_quality(text: str) -> str:
    t = (text or "").lower()
    if any(m in t for m in TAINT_MARKERS):
        return "tainted"
    if any(m in t for m in CLEAN_MARKERS):
        return "clean"
    return "neutral"


def visible(rows: list[dict], as_of: str) -> list[dict]:
    return [r for r in rows if r["reported_on"] <= as_of]


def select_outcome(rows: list[dict], as_of: str) -> tuple[dict | None, list[dict]]:
    """Return (chosen snapshot, superseded visible snapshots)."""
    vis = visible(rows, as_of)
    if not vis:
        return None, []
    chosen = max(vis, key=lambda r: (authority(r["measurement_definition"]), r["reported_on"]))
    return chosen, [r for r in vis if r is not chosen]


@dataclass
class Cell:
    """One ad in one scope, with its pooled evidence."""
    ad: str
    scope: str
    region: str | None
    eligible: int | None
    scope_cap: float | None
    ad_source: str
    deliveries: list[str] = field(default_factory=list)
    excluded_deliveries: list[tuple[str, str]] = field(default_factory=list)
    spend: float = 0.0
    impressions: int = 0
    clicks: int = 0
    outcomes: int | None = None
    outcome_status: str = "unavailable"
    outcome_reports: list[str] = field(default_factory=list)
    superseded_reports: list[str] = field(default_factory=list)
    outcome_settles_on: str | None = None
    sec_num: int | None = None
    sec_den: int | None = None
    sec_status: str = "unavailable"
    sec_window_days: int | None = None
    sec_settles_on: str | None = None
    secondary_reports: list[str] = field(default_factory=list)
    ad_cap: float | None = None
    ad_cap_units: int | None = None
    limit_id: str | None = None
    limit_reason: str | None = None
    meets_limit: bool | None = None

    @property
    def cpo(self) -> float | None:
        return self.spend / self.outcomes if self.outcome_status == "confirmed" and self.outcomes else None

    @property
    def rate(self) -> float | None:
        if self.sec_status == "confirmed" and self.sec_den:
            return 100.0 * self.sec_num / self.sec_den
        return None

    @property
    def key(self) -> tuple[str, str]:
        return self.ad, self.scope


@dataclass
class CaseEvidence:
    req: dict
    cells: list[Cell]
    scopes: list[dict]
    ab_tests: dict[str, list[dict]]
    segments: dict[str, list[dict]]
    peer_ads: list[dict]
    funnel: dict[str, list[dict]]
    notes: list[str] = field(default_factory=list)

    @property
    def limit(self) -> float:
        return float(self.req["secondary_limit_pct"])

    @property
    def operator(self) -> str:
        return self.req["secondary_operator"]

    def passes(self, rate: float) -> bool:
        return rate <= self.limit + 1e-9 if self.operator == "<=" else rate >= self.limit - 1e-9


def resolve_ad_cap(store: Store, scope_id: str, ad_id: str, as_of: str) -> dict | None:
    rows = [r for r in store.limits_by.get((scope_id, ad_id), [])
            if r["reported_on"] <= as_of and r["effective_on"] <= as_of]
    return max(rows, key=lambda r: (r["effective_on"], r["reported_on"])) if rows else None


def _pool_group(store: Store, rows: list[dict], as_of: str) -> tuple[list[dict], list[tuple[str, str]]]:
    """Decide which deliveries of one ad/scope to pool."""
    if len(rows) == 1:
        return rows, []
    notes = {r["delivery_id"]: " ".join(a["assignment_method"] for a in store.ab_by_delivery.get(r["delivery_id"], [])
                                        if a["reported_on"] <= as_of) for r in rows}
    if not any(assignment_quality(n) == "tainted" for n in notes.values()):
        return rows, []
    keep = [r for r in rows if not notes[r["delivery_id"]].lower().startswith(("refill", "second"))]
    keep = keep or [min(rows, key=lambda r: (r["delivery_date"], r["delivery_id"]))]
    dropped = [(r["delivery_id"], "assignment note shows contamination; not pooled")
               for r in rows if r not in keep]
    return keep, dropped


def build(store: Store, req: dict) -> CaseEvidence:
    as_of, event, metric = req["as_of"], req["success_event"], req["secondary_metric"]
    scopes = sorted(store.scopes_by_case.get(req["case_id"], []), key=lambda s: s["scope_id"])
    cells: list[Cell] = []
    funnel: dict[str, list[dict]] = {}
    tests: dict[str, list[dict]] = {}
    segments: dict[str, list[dict]] = {}
    notes: list[str] = []

    for scope in scopes:
        groups: dict[str, list[dict]] = {}
        for d in sorted(store.deliveries_by_scope.get(scope["scope_id"], []), key=lambda d: d["delivery_id"]):
            if d["delivery_date"] <= as_of:
                groups.setdefault(d["ad_id"], []).append(d)
        for ad_id, rows in sorted(groups.items()):
            keep, dropped = _pool_group(store, rows, as_of)
            ad = store.ads[ad_id]
            cell = Cell(ad=ad_id, scope=scope["scope_id"], region=scope["region"], eligible=scope["eligible"],
                        scope_cap=scope["max_spend_usd"], ad_source=ad["ad_source"], excluded_deliveries=dropped)
            out_status, sec_status = [], []
            num = den = 0
            for d in keep:
                did = d["delivery_id"]
                cell.deliveries.append(did)
                cell.spend += d["spend_usd"]
                cell.impressions += d["impressions"]
                cell.clicks += d["clicks"]
                o, superseded = select_outcome(store.outcomes_by.get((did, event), []), as_of)
                cell.superseded_reports += [r["report_id"] for r in superseded]
                if o is None:
                    out_status.append("unavailable")
                elif o["count"] is None:
                    out_status.append("pending")
                    cell.outcome_reports.append(o["report_id"])
                    cell.outcome_settles_on = o["settles_on"]
                else:
                    out_status.append("confirmed")
                    cell.outcome_reports.append(o["report_id"])
                    cell.outcomes = (cell.outcomes or 0) + o["count"]
                q_rows = visible(store.secondary_by.get((did, metric), []), as_of)
                q = max(q_rows, key=lambda r: r["reported_on"]) if q_rows else None
                if q is None:
                    sec_status.append("unavailable")
                else:
                    cell.secondary_reports.append(q["report_id"])
                    cell.sec_window_days = q["window_days"]
                    if q["numerator"] is None:
                        sec_status.append("pending")
                        cell.sec_settles_on = q["settles_on"]
                        cell.sec_den = q["denominator"]
                    else:
                        sec_status.append("confirmed")
                        num += q["numerator"]
                        den += q["denominator"]
                funnel[did] = [r for r in visible(store.outcomes_by_delivery.get(did, []), as_of) if r["stage"] == "funnel"]
                for a in store.ab_by_delivery.get(did, []):
                    if a["reported_on"] <= as_of:
                        tests.setdefault(a["comparison_id"], [])
                segs = [s for s in store.segments_by_delivery.get(did, []) if s["reported_on"] <= as_of]
                if segs:
                    segments[did] = sorted(segs, key=lambda s: s["segment_start_ms"])
            for status_list, attr in ((out_status, "outcome_status"), (sec_status, "sec_status")):
                if "pending" in status_list:
                    setattr(cell, attr, "pending")
                elif "unavailable" in status_list:
                    setattr(cell, attr, "unavailable")
                else:
                    setattr(cell, attr, "confirmed")
            if cell.outcome_status != "confirmed":
                cell.outcomes = None if cell.outcome_status == "unavailable" else cell.outcomes
            if cell.sec_status == "confirmed":
                cell.sec_num, cell.sec_den = num, den
            lim = resolve_ad_cap(store, scope["scope_id"], ad_id, as_of)
            if lim:
                cell.ad_cap, cell.ad_cap_units = lim["max_spend_usd"], lim["remaining_capacity"]
                cell.limit_id, cell.limit_reason = lim["limit_id"], lim["reason"]
            cells.append(cell)
            if dropped:
                notes.append(f"{ad_id} in {scope['scope_id']}: excluded {', '.join(d for d, _ in dropped)} from pooling")

    ev = CaseEvidence(req=req, cells=cells, scopes=scopes, ab_tests={}, segments=segments,
                      peer_ads=[a for a in store.ads.values()
                                if a["campaign_id"] == req["campaign_id"] and a["ad_source"] == "peer"],
                      funnel=funnel, notes=notes)
    for cid in sorted(tests):
        ev.ab_tests[cid] = [a for a in store.ab_by_comparison[cid] if a["reported_on"] <= as_of]
    for c in cells:
        if c.rate is not None:
            c.meets_limit = ev.passes(c.rate)
    return ev
