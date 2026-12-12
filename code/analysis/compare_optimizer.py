"""Compare the greedy allocator with an exact MILP allocator on every request.

Also reports which constraints bind and which data situations could break greedy optimality.
Usage: python code/analysis/compare_optimizer.py [--show N]
"""
import argparse
import json
from collections import Counter, defaultdict

from evidence import (DATASET_DIR, Store, candidates, exact, fundable, greedy, load_csv,
                      objective)


def binding(req, alloc, cands):
    """Which constraint stopped each funded item: ad cap, scope cap or budget."""
    out = Counter()
    left = float(req["budget_usd"]) - sum(a["usd"] for a in alloc)
    by_scope = defaultdict(float)
    for a in alloc:
        by_scope[a["scope"]] += a["usd"]
    caps = {(c["ad"], c["scope"]): c for c in cands}
    for a in alloc:
        c = caps[(a["ad"], a["scope"])]
        if c["ad_cap"] is not None and abs(a["usd"] - c["ad_cap"]) < 1e-6:
            out["ad_cap"] += 1
        elif abs(by_scope[a["scope"]] - c["scope_cap"]) < 1e-6:
            out["scope_cap"] += 1
        elif left < 1e-6:
            out["budget"] += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", type=int, default=5)
    args = ap.parse_args()

    store = Store.load()
    sets = {"sample": load_csv(DATASET_DIR / "sample_marketing_requests.csv"),
            "scored": load_csv(DATASET_DIR / "marketing_requests.csv")}
    worked = load_csv(DATASET_DIR / "sample_output.csv")

    for name, reqs in sets.items():
        stats = Counter()
        diffs = []
        for cid, req in reqs.items():
            cands = candidates(store, req)
            g, gl = greedy(req, cands)
            e, el = exact(req, cands)
            gap = objective(e) - objective(g)
            stats["cases"] += 1
            stats["budget_binds"] += gl < 1e-6
            stats["no_fundable"] += not g
            b = binding(req, g, cands)
            for k, v in b.items():
                stats[f"items_stopped_by_{k}"] += v
            if gap > 1e-6:
                diffs.append((cid, gap, g, e))
            stats["greedy_optimal"] += gap <= 1e-6

            items = [c for c in cands if fundable(c)]
            keys = Counter((c["ad"], c["scope"]) for c in items)
            stats["cases_multi_delivery_same_ad_scope"] += any(v > 1 for v in keys.values())
            # Unit capacity tighter than the dollar cap?
            for c in items:
                if c["ad_cap_units"] is not None and c["cpo"]:
                    unit_dollars = c["ad_cap_units"] * c["cpo"]
                    if c["ad_cap"] is None or unit_dollars < c["ad_cap"] - 1e-6:
                        stats["items_unit_capacity_tighter"] += 1
            # Does the ad-limit version rule change the plan?
            alt = {}
            for rule in ("latest_visible", "effective_as_of", "effective_deadline"):
                a, _ = greedy(req, candidates(store, req, rule))
                alt[rule] = sorted((x["ad"], x["scope"], x["usd"]) for x in a)
            stats["cases_limit_rule_sensitive"] += len({json.dumps(v) for v in alt.values()}) > 1
            # Pooled guardrail: blended rate of funded items vs the limit (spend-weighted).
            funded = {(x["ad"], x["scope"]): x["usd"] for x in g}
            rates = [(funded[(c["ad"], c["scope"])], c["rate"]) for c in items if (c["ad"], c["scope"]) in funded]
            if rates:
                blended = sum(w * r for w, r in rates) / sum(w for w, _ in rates)
                lim = float(req["secondary_limit_pct"])
                ok = blended <= lim + 1e-9 if req["secondary_operator"] == "<=" else blended >= lim - 1e-9
                stats["blended_guardrail_violations"] += not ok
            # Worked plans: do they fund anything dearer than the cheapest fundable item?
            if name == "sample" and items:
                best = min(c["cpo"] for c in items)
                plan = json.loads(worked[cid]["allocations_json"])
                cpo = {(c["ad"], c["scope"]): c["cpo"] for c in items}
                stats["worked_plans_funding_above_min_cpo"] += any(
                    cpo.get((a["ad_variant_id"], a["scope"]["scope_id"]), best) > best + 1e-9 for a in plan)
        print(f"== {name} ==")
        for k in sorted(stats):
            print(f"  {k:42s} {stats[k]}")
        for cid, gap, g, e in diffs[: args.show]:
            print(f"  {cid} objective gap {gap:.4f}\n    greedy {g}\n    exact  {e}")


if __name__ == "__main__":
    main()
