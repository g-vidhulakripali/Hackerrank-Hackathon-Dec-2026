"""Budget allocation: greedy proposal certified by an exact MILP.

Objective: maximize total value per dollar times dollars spent, where value per dollar is
outcomes per dollar (cost_per_outcome, max_confirmed_outcomes) or net value per dollar
(net_value). Constraints: per-ad cap, per-scope cap, shared caps across ads, total budget.

With nested caps (ad within scope within budget) greedy is optimal; the MILP certifies that
for every case and takes over when a constraint cuts across scopes.
"""
from __future__ import annotations

from dataclasses import dataclass

from .evidence import CaseEvidence, Cell
from .spec import RequestSpec

EPS = 1e-6


@dataclass
class Funding:
    cell: Cell
    usd: float
    vpd: float
    stopped_by: str = ""


def value_per_dollar(cell: Cell, req: dict, spec: RequestSpec) -> float:
    if req["objective"] == "net_value":
        value = spec.unit_values.get(cell.ad)
        if value is None and req.get("outcome_value_usd"):
            value = float(req["outcome_value_usd"])
        if value is not None:
            incentive = float(req["incentive_cost_usd"]) if req.get("incentive_cost_usd") else 0.0
            return (value - incentive) / cell.cpo - 1.0
    return 1.0 / cell.cpo


def gate(cell: Cell, spec: RequestSpec) -> str | None:
    """Reason a cell cannot be funded today, or None if it can."""
    if cell.ad_source != "campaign":
        return "peer ad"
    if cell.eligible != 1:
        return "scope not eligible"
    if not cell.scope_cap:
        return "scope has no spend cap"
    if cell.outcome_status != "confirmed":
        return f"primary outcome {cell.outcome_status}"
    if not cell.outcomes:
        return "no qualifying outcomes"
    if cell.sec_status != "confirmed":
        return f"secondary metric {cell.sec_status}"
    if cell.meets_limit is not True:
        return "fails secondary limit"
    if cell.ad_cap is not None and cell.ad_cap <= 0:
        return "ad cap is zero"
    if spec.excludes(cell.ad, cell.scope):
        return "excluded by a validated constraint"
    if spec.min_outcomes and cell.outcomes < spec.min_outcomes:
        return f"fewer than {spec.min_outcomes} confirmed outcomes"
    if spec.unit_values and cell.ad not in spec.unit_values:
        return "no stated unit value"
    return None


def _items(ev: CaseEvidence, spec: RequestSpec) -> list[tuple[Cell, float]]:
    items = []
    for c in ev.cells:
        if gate(c, spec) is None:
            v = value_per_dollar(c, ev.req, spec)
            if ev.req["objective"] == "net_value" and v <= 0:
                continue
            items.append((c, v))
    # Deterministic order: value per dollar, then lower secondary rate, then more outcomes, then IDs.
    items.sort(key=lambda t: (-round(t[1], 12), t[0].rate if t[0].rate is not None else 1e9,
                              -(t[0].outcomes or 0), t[0].ad, t[0].scope))
    return items


def greedy(ev: CaseEvidence, spec: RequestSpec) -> tuple[list[Funding], float]:
    budget = float(ev.req["budget_usd"])
    room: dict[str, float] = {}
    shared_used = [0.0 for _ in spec.shared_caps]
    plan = []
    for cell, vpd in _items(ev, spec):
        room.setdefault(cell.scope, cell.scope_cap)
        limits = {"scope cap": room[cell.scope], "budget": budget}
        if cell.ad_cap is not None:
            limits["ad cap"] = cell.ad_cap
        for i, sc in enumerate(spec.shared_caps):
            if cell.ad in sc.ads:
                limits["shared cap"] = sc.cap_usd - shared_used[i]
        stopped_by, amount = min(limits.items(), key=lambda kv: kv[1])
        amount = round(amount, 2)
        if amount <= EPS:
            continue
        plan.append(Funding(cell, amount, vpd, stopped_by))
        room[cell.scope] -= amount
        budget -= amount
        for i, sc in enumerate(spec.shared_caps):
            if cell.ad in sc.ads:
                shared_used[i] += amount
    return plan, round(budget, 2)


def exact(ev: CaseEvidence, spec: RequestSpec) -> tuple[list[Funding], float]:
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    items = _items(ev, spec)
    budget = float(ev.req["budget_usd"])
    if not items:
        return [], budget
    n = len(items)
    vpd = np.array([v for _, v in items])
    upper = np.array([c.ad_cap if c.ad_cap is not None else budget for c, _ in items], dtype=float)
    rows, rhs = [np.ones(n)], [budget]
    for scope in sorted({c.scope for c, _ in items}):
        rows.append(np.array([1.0 if c.scope == scope else 0.0 for c, _ in items]))
        rhs.append(next(c.scope_cap for c, _ in items if c.scope == scope))
    for sc in spec.shared_caps:
        rows.append(np.array([1.0 if c.ad in sc.ads else 0.0 for c, _ in items]))
        rhs.append(sc.cap_usd)
    # A tiny tie-break term keeps the solution unique and matching the greedy order.
    tiebreak = np.array([1e-9 * (n - i) for i in range(n)])
    res = milp(c=-(vpd + tiebreak), constraints=LinearConstraint(np.vstack(rows), -np.inf, np.array(rhs)),
               bounds=Bounds(np.zeros(n), upper), integrality=np.zeros(n))
    if not res.success:
        raise RuntimeError(f"MILP failed for {ev.req['case_id']}: {res.message}")
    plan = [Funding(c, round(float(x), 2), v) for (c, v), x in zip(items, res.x) if x > EPS]
    return plan, round(budget - sum(f.usd for f in plan), 2)


def objective(plan: list[Funding]) -> float:
    return sum(f.usd * f.vpd for f in plan)


def allocate(ev: CaseEvidence, spec: RequestSpec) -> tuple[list[Funding], float, dict]:
    """Greedy plan, certified by the MILP. Returns (plan, unallocated, certificate)."""
    g_plan, g_left = greedy(ev, spec)
    e_plan, e_left = exact(ev, spec)
    gap = objective(e_plan) - objective(g_plan)
    cert = {"greedy_objective": round(objective(g_plan), 6), "exact_objective": round(objective(e_plan), 6),
            "used": "greedy"}
    if gap > 1e-6:
        cert["used"] = "exact"
        return e_plan, e_left, cert
    return g_plan, g_left, cert
