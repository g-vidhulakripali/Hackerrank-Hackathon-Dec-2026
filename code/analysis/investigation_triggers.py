"""Measure which investigation probes each request would trigger, and which ones change the plan.

A probe "fires" when a deterministic detector finds a gap or conflict in the baseline evidence.
A probe is "decision-changing" when resolving it changes the allocation; otherwise it only adds
explanation. Question-text constraints are parsed with simple regexes here; the agent would use
its request interpreter instead.

Usage: python code/analysis/investigation_triggers.py
"""
import re
from collections import Counter

from evidence import (DATASET_DIR, Store, candidates, fundable, greedy, latest_visible, load_csv,
                      value_per_dollar)

CREATIVE_WORDS = re.compile(r"timestamp|opening|segment|video|frame|playback|scene|image|still|photo|"
                            r"copy|wording|sentence|headline|caption|creative brief|crop", re.I)
PEER_WORDS = re.compile(r"peer|competitor|benchmark|borrow", re.I)
TEST_WORDS = re.compile(r"\btest\b|experiment|comparison|\barm\b", re.I)


def plan_key(alloc):
    return sorted((a["ad"], a["scope"], round(a["usd"], 2)) for a in alloc)


def text_constraints(req):
    q = req["question"]
    out = {}
    m = re.search(r"at least (\d+) (?:confirmed|qualifying|settled)", q, re.I)
    if m:
        out["min_outcomes"] = int(m.group(1))
    vals = dict((ad, float(v)) for v, ad in re.findall(r"\$(\d+(?:\.\d+)?) per qualifying unit for (ad_\d+)", q))
    vals.update((ad, float(v)) for v, ad in re.findall(r"and \$(\d+(?:\.\d+)?) for (ad_\d+)", q))
    if vals:
        out["unit_values"] = vals
    m = re.search(r"shared cap covers ((?:ad_\d+(?:, | and )?)+) together", q)
    if m:
        caps = re.findall(r"shared cap published and effective on (\d{4}-\d\d-\d\d) (?:was|is) \$(\d+)", q)
        eff = [float(v) for d, v in sorted(caps) if d <= req["as_of"]]
        if eff:
            out["shared_cap"] = (set(re.findall(r"ad_\d+", m.group(1))), eff[-1])
    return out


def constrained_plan(req, cands, tc):
    """Greedy with question-text constraints applied (gate, per-ad values, shared cap)."""
    req = dict(req)
    cands = [dict(c) for c in cands]
    if "min_outcomes" in tc:
        cands = [c for c in cands if (c["outcomes"] or 0) >= tc["min_outcomes"]]
    if "unit_values" in tc:
        vals = tc["unit_values"]
        cands = [c for c in cands if c["ad"] in vals]
        for c in cands:
            c["_value"] = vals[c["ad"]]
    alloc, left = [], float(req["budget_usd"])
    room, group_used = {}, 0.0
    group, group_cap = tc.get("shared_cap", (set(), None))

    def vpd(c):
        if "_value" in c:
            return c["_value"] / c["cpo"] - 1.0
        return value_per_dollar(c, req)

    seen = set()
    for c in sorted([c for c in cands if fundable(c)], key=lambda c: -vpd(c)):
        if (c["ad"], c["scope"]) in seen or vpd(c) <= 0 and req["objective"] == "net_value":
            continue
        seen.add((c["ad"], c["scope"]))
        room.setdefault(c["scope"], c["scope_cap"])
        amt = min(room[c["scope"]], left, c["ad_cap"] if c["ad_cap"] is not None else float("inf"))
        if c["ad"] in group and group_cap is not None:
            amt = min(amt, group_cap - group_used)
        if amt <= 0:
            continue
        alloc.append({"ad": c["ad"], "scope": c["scope"], "usd": amt, "vpd": vpd(c)})
        room[c["scope"]] -= amt
        left -= amt
        if c["ad"] in group:
            group_used += amt
    return alloc, left


def earliest_snapshot_plan(store, req):
    """Plan if the agent used the first visible outcome snapshot instead of the latest."""
    cands = candidates(store, req)
    for c in cands:
        rows = [r for r in store.outcomes_by.get((c["delivery"], req["success_event"]), [])
                if r["reported_on"] <= req["as_of"]]
        if len(rows) > 1:
            first = min(rows, key=lambda r: r["reported_on"])
            c["outcomes"] = first["count"]
            c["cpo"] = c["spend"] / first["count"] if first["count"] else None
    return greedy(req, cands)


def main() -> None:
    store = Store.load()
    for name, path in (("sample", "sample_marketing_requests.csv"), ("scored", "marketing_requests.csv")):
        reqs = load_csv(DATASET_DIR / path)
        fired, changed, rounds, llm = Counter(), Counter(), Counter(), Counter()
        for cid, req in reqs.items():
            as_of = req["as_of"]
            cands = candidates(store, req)
            base, _ = greedy(req, cands)
            base_k = plan_key(base)
            funded = {(a["ad"], a["scope"]) for a in base}
            fund = [c for c in cands if fundable(c)]
            redecide = False

            # 1. Snapshot supersession on any candidate's outcome.
            multi = [c for c in cands if len([r for r in store.outcomes_by.get((c["delivery"], req["success_event"]), [])
                                              if r["reported_on"] <= as_of]) > 1]
            if multi:
                fired["superseding_snapshots"] += 1
                alt, _ = earliest_snapshot_plan(store, req)
                if plan_key(alt) != base_k:
                    changed["superseding_snapshots"] += 1
                    redecide = True
            # 2. Pending result on a candidate that would outrank a funded item in its scope.
            for c in cands:
                if (c["secondary_pending"] or c["outcome_pending"]) and c["eligible"] == 1:
                    rivals = [f for f in fund if f["scope"] == c["scope"] and (f["ad"], f["scope"]) in funded]
                    if c["cpo"] and rivals and c["cpo"] < min(r["cpo"] for r in rivals):
                        fired["pending_could_outrank"] += 1
                        break
            # 3. Completed A/B test visible at cutoff touching a candidate delivery.
            tests = {r["comparison_id"] for c in cands for r in store.ab_by_delivery.get(c["delivery"], [])
                     if r["reported_on"] <= as_of}
            if tests:
                fired["ab_test_visible"] += 1
                if any(len({r["delivery_id"] for r in store.ab_by_comparison[t] if r["arm_id"] == arm}) > 1
                       for t in tests for arm in {r["arm_id"] for r in store.ab_by_comparison[t]}):
                    fired["ab_arm_needs_pooling_check"] += 1
            # 4. Several deliveries for one ad in one scope.
            keys = Counter((c["ad"], c["scope"]) for c in fund)
            if any(v > 1 for v in keys.values()):
                fired["multi_delivery_same_ad_scope"] += 1
                redecide = True
            # 5. Ad-limit versions in conflict.
            if any(len([r for r in store.limits_by.get((c["scope"], c["ad"]), []) if r["reported_on"] <= as_of]) > 1
                   for c in cands):
                fired["limit_versions"] += 1
                alt, _ = greedy(req, candidates(store, req, "latest_visible"))
                if plan_key(alt) != base_k:
                    changed["limit_versions"] += 1
            # 6. Constraints stated only in the question text.
            tc = text_constraints(req)
            if tc:
                fired["question_text_constraints"] += 1
                alt, _ = constrained_plan(req, cands, tc)
                if plan_key(alt) != base_k:
                    changed["question_text_constraints"] += 1
                    redecide = True
                for k in tc:
                    fired[f"  text:{k}"] += 1
            # 7. Funded item one failure away from the limit.
            lim, op = float(req["secondary_limit_pct"]), req["secondary_operator"]
            for c in fund:
                if (c["ad"], c["scope"]) in funded and c["secondary_den"]:
                    if op == "<=":
                        nxt = 100.0 * (c["secondary_num"] + 1) / c["secondary_den"]
                        fragile = nxt > lim
                    else:
                        nxt = 100.0 * (c["secondary_num"] - 1) / c["secondary_den"]
                        fragile = nxt < lim
                    if fragile:
                        fired["funded_item_one_failure_from_limit"] += 1
                        break
            # 8. Ineligible or peer scope that looks better than what was funded.
            if base:
                worst = min(a["vpd"] for a in base)
                if any(c["cpo"] and c["eligible"] != 1 and 1 / c["cpo"] > worst for c in cands):
                    fired["blocked_scope_looks_better"] += 1
            # 9. Funnel proxy leader differs from the outcome leader.
            proxy_leader = None
            best = -1
            for c in cands:
                for r in store.events_by_delivery.get(c["delivery"], []):
                    if r["stage"] == "funnel" and r["reported_on"] <= as_of and (r["count"] or 0) > best:
                        best, proxy_leader = r["count"] or 0, (c["ad"], c["scope"])
            if proxy_leader and fund:
                outcome_leader = max(fund, key=lambda c: c["outcomes"])
                if proxy_leader != (outcome_leader["ad"], outcome_leader["scope"]):
                    fired["proxy_leader_differs"] += 1
            # 10. Creative and peer probes, only when the question asks.
            creative = bool(CREATIVE_WORDS.search(req["question"]))
            has_segments = any(store.segments_by_delivery.get(c["delivery"]) for c in cands)
            if creative:
                fired["creative_probe"] += 1
                if has_segments:
                    fired["  creative_probe_with_segments"] += 1
            peer = bool(PEER_WORDS.search(req["question"]))
            if peer:
                fired["peer_probe"] += 1
            if TEST_WORDS.search(req["question"]):
                fired["test_design_needed"] += 1
            if not base:
                fired["nothing_fundable"] += 1

            r = 1 + redecide + (creative or peer)
            rounds[r] += 1
            llm[2 + (creative or peer)] += 1  # interpreter + composer (+ creative analyst)
        print(f"== {name}: {len(reqs)} requests ==")
        for k in sorted(fired, key=lambda k: (k.startswith("  "), k)):
            ch = f"  changes plan in {changed[k]}" if k in changed else ""
            print(f"  {k:40s} fires {fired[k]:4d}{ch}")
        print("  investigation rounds per case:", dict(sorted(rounds.items())))
        print("  model calls per case (before caching):", dict(sorted(llm.items())))


if __name__ == "__main__":
    main()
