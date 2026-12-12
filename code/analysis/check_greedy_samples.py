"""Compare the greedy allocator with the 37 worked sample plans.

Usage: python code/analysis/check_greedy_samples.py [--limit-rule RULE] [--verbose]
"""
import argparse
import json

from evidence import DATASET_DIR, Store, candidates, greedy, load_csv


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-rule", default="effective_as_of",
                    choices=["latest_visible", "effective_as_of", "effective_deadline"])
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    store = Store.load()
    reqs = load_csv(DATASET_DIR / "sample_marketing_requests.csv")
    worked = load_csv(DATASET_DIR / "sample_output.csv")
    alloc_ok = left_ok = 0
    for cid, req in reqs.items():
        expected = sorted((a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"]))
                          for a in json.loads(worked[cid]["allocations_json"]))
        alloc, left = greedy(req, candidates(store, req, args.limit_rule))
        got = sorted((a["ad"], a["scope"], float(a["usd"])) for a in alloc)
        a_match = got == expected
        l_match = abs(left - float(worked[cid]["unallocated_budget_usd"])) < 0.01
        alloc_ok += a_match
        left_ok += l_match
        if args.verbose or not (a_match and l_match):
            print(f"{cid} {req['objective']} budget={req['budget_usd']} alloc_match={a_match} unallocated_match={l_match}")
            print(f"  expected {expected} unallocated={worked[cid]['unallocated_budget_usd']}")
            print(f"  greedy   {got} unallocated={round(left, 2)}")
    print(f"limit rule={args.limit_rule}: allocations {alloc_ok}/{len(reqs)}, unallocated {left_ok}/{len(reqs)}")


if __name__ == "__main__":
    main()
