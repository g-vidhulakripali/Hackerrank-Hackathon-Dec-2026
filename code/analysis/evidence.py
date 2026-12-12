"""Read-only evidence access and allocation helpers used by the analysis scripts.

This is an exploratory starting point for the agent's deterministic core: it loads the
SQLite inputs into memory, builds per-case candidates as of the request cutoff, and
offers a greedy allocator plus an exact (MILP) allocator for comparison.
"""
from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

DATASET_DIR = Path(__file__).resolve().parents[2] / "dataset"
EPS = 1e-9


def _rows(dataset: Path, name: str) -> list[dict]:
    con = sqlite3.connect(f"file:{(dataset / f'{name}.sqlite').as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {name}")]
    finally:
        con.close()


def load_csv(path: Path) -> dict[str, dict]:
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["case_id"]: r for r in csv.DictReader(fh)}


@dataclass
class Store:
    dataset: Path
    scopes: list[dict] = field(default_factory=list)
    deliveries: list[dict] = field(default_factory=list)
    outcomes: list[dict] = field(default_factory=list)
    secondary: list[dict] = field(default_factory=list)
    limits: list[dict] = field(default_factory=list)
    ab_tests: list[dict] = field(default_factory=list)
    segments: list[dict] = field(default_factory=list)
    ads: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, dataset: Path = DATASET_DIR) -> "Store":
        s = cls(dataset=dataset)
        s.scopes = _rows(dataset, "case_scopes")
        s.deliveries = _rows(dataset, "delivery_report")
        s.outcomes = _rows(dataset, "outcome_reports")
        s.secondary = _rows(dataset, "secondary_reports")
        s.limits = _rows(dataset, "ad_limits")
        s.ab_tests = _rows(dataset, "ab_tests")
        s.segments = _rows(dataset, "video_segment_metrics")
        s.ads = {r["ad_id"]: r for r in _rows(dataset, "ads")}
        s._index()
        return s

    def _index(self) -> None:
        self.scopes_by_case = defaultdict(list)
        for r in self.scopes:
            self.scopes_by_case[r["case_id"]].append(r)
        self.deliveries_by_scope = defaultdict(list)
        for r in self.deliveries:
            self.deliveries_by_scope[r["scope_id"]].append(r)
        self.outcomes_by = defaultdict(list)
        self.events_by_delivery = defaultdict(list)
        for r in self.outcomes:
            self.outcomes_by[(r["delivery_id"], r["event"])].append(r)
            self.events_by_delivery[r["delivery_id"]].append(r)
        self.secondary_by = defaultdict(list)
        for r in self.secondary:
            self.secondary_by[(r["delivery_id"], r["metric"])].append(r)
        self.limits_by = defaultdict(list)
        for r in self.limits:
            self.limits_by[(r["scope_id"], r["ad_id"])].append(r)
        self.ab_by_delivery = defaultdict(list)
        self.ab_by_comparison = defaultdict(list)
        for r in self.ab_tests:
            self.ab_by_delivery[r["delivery_id"]].append(r)
            self.ab_by_comparison[r["comparison_id"]].append(r)
        self.segments_by_delivery = defaultdict(list)
        for r in self.segments:
            self.segments_by_delivery[r["delivery_id"]].append(r)


def latest_visible(rows: list[dict], as_of: str) -> dict | None:
    """Latest snapshot reported on or before the cutoff."""
    vis = [r for r in rows if r["reported_on"] <= as_of]
    return max(vis, key=lambda r: r["reported_on"]) if vis else None


def resolve_ad_cap(store: Store, scope_id: str, ad_id: str, as_of: str, deadline: str,
                   rule: str = "effective_as_of") -> dict | None:
    """Pick the ad-limit row that governs today's booking.

    rule: effective_as_of - reported and effective by the cutoff, latest effective date wins (default)
          effective_deadline - effective by the decision deadline
          latest_visible  - any row reported by the cutoff, even if effective later. Wrong in
                            37 scored cases: it applies "next release" rows dated after the deadline.
    """
    rows = [r for r in store.limits_by.get((scope_id, ad_id), []) if r["reported_on"] <= as_of]
    if rule == "effective_as_of":
        rows = [r for r in rows if r["effective_on"] <= as_of]
    elif rule == "effective_deadline":
        rows = [r for r in rows if r["effective_on"] <= deadline]
    return max(rows, key=lambda r: (r["effective_on"], r["reported_on"])) if rows else None


def candidates(store: Store, req: dict, limit_rule: str = "effective_as_of") -> list[dict]:
    """One row per delivery in the case's scopes, with metrics visible at the cutoff."""
    as_of, deadline = req["as_of"], req["decision_deadline"]
    event, metric = req["success_event"], req["secondary_metric"]
    op, limit = req["secondary_operator"], float(req["secondary_limit_pct"])
    out = []
    for scope in store.scopes_by_case.get(req["case_id"], []):
        for d in store.deliveries_by_scope.get(scope["scope_id"], []):
            if d["delivery_date"] > as_of:
                continue
            o = latest_visible(store.outcomes_by.get((d["delivery_id"], event), []), as_of)
            q = latest_visible(store.secondary_by.get((d["delivery_id"], metric), []), as_of)
            n = o["count"] if o else None
            rate = None
            if q and q["numerator"] is not None and q["denominator"]:
                rate = 100.0 * q["numerator"] / q["denominator"]
            meets = None
            if rate is not None:
                meets = rate <= limit + EPS if op == "<=" else rate >= limit - EPS
            lim = resolve_ad_cap(store, scope["scope_id"], d["ad_id"], as_of, deadline, limit_rule)
            out.append({
                "case_id": req["case_id"], "scope": scope["scope_id"], "region": scope["region"],
                "eligible": scope["eligible"], "scope_cap": scope["max_spend_usd"],
                "ad": d["ad_id"], "ad_source": store.ads[d["ad_id"]]["ad_source"],
                "delivery": d["delivery_id"], "spend": d["spend_usd"],
                "outcomes": n, "outcome_report": o["report_id"] if o else None,
                "outcome_pending": bool(o and o["count"] is None),
                "cpo": d["spend_usd"] / n if n else None,
                "rate": rate, "meets_limit": meets,
                "secondary_report": q["report_id"] if q else None,
                "secondary_pending": bool(q and q["numerator"] is None),
                "secondary_num": q["numerator"] if q else None,
                "secondary_den": q["denominator"] if q else None,
                "ad_cap": lim["max_spend_usd"] if lim else None,
                "ad_cap_units": lim["remaining_capacity"] if lim else None,
                "limit_id": lim["limit_id"] if lim else None,
            })
    return out


def fundable(c: dict) -> bool:
    return bool(c["eligible"] == 1 and c["ad_source"] == "campaign" and c["outcomes"]
                and c["meets_limit"] is True and c["scope_cap"]
                and (c["ad_cap"] is None or c["ad_cap"] > 0))


def value_per_dollar(c: dict, req: dict) -> float:
    """Marginal objective per dollar: outcomes per $ or, for net_value, net value per $."""
    if req["objective"] == "net_value" and req.get("outcome_value_usd"):
        return float(req["outcome_value_usd"]) / c["cpo"] - 1.0
    return 1.0 / c["cpo"]


def _items(cands: list[dict], req: dict) -> list[dict]:
    """Fundable (ad, scope) items; if an ad has several deliveries in a scope, keep the first seen."""
    seen, items = set(), []
    for c in cands:
        key = (c["ad"], c["scope"])
        if fundable(c) and key not in seen:
            if req["objective"] == "net_value" and value_per_dollar(c, req) <= 0:
                continue
            seen.add(key)
            items.append(c)
    return items


def greedy(req: dict, cands: list[dict]) -> tuple[list[dict], float]:
    budget = float(req["budget_usd"])
    room: dict[str, float] = {}
    alloc = []
    for c in sorted(_items(cands, req), key=lambda c: -value_per_dollar(c, req)):
        room.setdefault(c["scope"], c["scope_cap"])
        cap = c["ad_cap"] if c["ad_cap"] is not None else float("inf")
        amt = min(room[c["scope"]], budget, cap)
        if amt <= 0:
            continue
        alloc.append({"ad": c["ad"], "scope": c["scope"], "usd": amt, "vpd": value_per_dollar(c, req)})
        room[c["scope"]] -= amt
        budget -= amt
    return alloc, budget


def exact(req: dict, cands: list[dict], integer: bool = True) -> tuple[list[dict], float]:
    """Exact allocation by mixed-integer linear programming (scipy/HiGHS)."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    items = _items(cands, req)
    budget = float(req["budget_usd"])
    if not items:
        return [], budget
    vpd = np.array([value_per_dollar(c, req) for c in items])
    upper = np.array([c["ad_cap"] if c["ad_cap"] is not None else budget for c in items], dtype=float)
    scopes = sorted({c["scope"] for c in items})
    rows, rhs = [np.ones(len(items))], [budget]
    for s in scopes:
        rows.append(np.array([1.0 if c["scope"] == s else 0.0 for c in items]))
        rhs.append(next(c["scope_cap"] for c in items if c["scope"] == s))
    res = milp(c=-vpd, constraints=LinearConstraint(np.vstack(rows), -np.inf, np.array(rhs)),
               bounds=Bounds(np.zeros(len(items)), upper),
               integrality=np.ones(len(items)) if integer else np.zeros(len(items)))
    if not res.success:
        raise RuntimeError(f"{req['case_id']}: {res.message}")
    alloc = [{"ad": c["ad"], "scope": c["scope"], "usd": round(float(x), 6), "vpd": v}
             for c, x, v in zip(items, res.x, vpd) if x > 1e-6]
    return alloc, budget - sum(a["usd"] for a in alloc)


def objective(alloc: list[dict]) -> float:
    return sum(a["usd"] * a["vpd"] for a in alloc)
