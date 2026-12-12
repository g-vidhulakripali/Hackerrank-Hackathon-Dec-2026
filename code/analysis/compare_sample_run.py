"""Compare an agent run on the sample requests with dataset/sample_output.csv.

Usage: .venv/Scripts/python code/analysis/compare_sample_run.py code/sample_run.csv [--verbose]
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def load(path):
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["case_id"]: r for r in csv.DictReader(fh)}


def metrics(rows):
    out = {}
    for m in json.loads(rows):
        key = (m["ad_variant_id"], m["scope"]["scope_id"])
        out[key] = (m["primary"]["value"], m["primary"]["status"], m["secondary"]["value"],
                    m["secondary"]["status"], m["secondary"]["meets_limit"])
    return out


def main():
    run = load(sys.argv[1])
    exp = load(DATASET / "sample_output.csv")
    verbose = "--verbose" in sys.argv
    score = Counter()
    for cid, e in exp.items():
        r = run.get(cid)
        if r is None:
            score["missing"] += 1
            continue
        alloc = lambda x: sorted((a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"]))
                                 for a in json.loads(x["allocations_json"]))
        a_ok = alloc(r) == alloc(e)
        u_ok = abs(float(r["unallocated_budget_usd"]) - float(e["unallocated_budget_usd"])) < 0.01
        em, rm = metrics(e["decision_metrics_json"]), metrics(r["decision_metrics_json"])
        m_hit = sum(1 for k, v in em.items() if k in rm and _close(rm[k], v))
        e_refs = {x["source_id"] for x in json.loads(e["evidence_refs_json"])}
        r_refs = {x["source_id"] for x in json.loads(r["evidence_refs_json"])}
        e_cmp = {x.get("comparison_id") for x in json.loads(e["comparisons_json"]) if x["status"] == "analyzed"}
        r_cmp = {x.get("comparison_id") for x in json.loads(r["comparisons_json"]) if x["status"] == "analyzed"}
        score["alloc"] += a_ok
        score["unallocated"] += u_ok
        score["metric_rows_expected"] += len(em)
        score["metric_rows_matched"] += m_hit
        score["metric_rows_extra"] += len(set(rm) - set(em))
        score["refs_expected"] += len(e_refs)
        score["refs_recalled"] += len(e_refs & r_refs)
        score["analyzed_tests_expected"] += len(e_cmp)
        score["analyzed_tests_found"] += len(e_cmp & r_cmp)
        if verbose and (m_hit < len(em) or not a_ok):
            print(cid, "alloc", a_ok, "metrics", m_hit, "/", len(em))
            for k, v in em.items():
                if k not in rm or not _close(rm[k], v):
                    print("   expected", k, v, "got", rm.get(k))
            print("   missing refs", sorted(e_refs - r_refs)[:8])
    n = len(exp)
    print(f"allocations {score['alloc']}/{n}, unallocated {score['unallocated']}/{n}")
    print(f"decision metric rows {score['metric_rows_matched']}/{score['metric_rows_expected']} "
          f"(extra rows {score['metric_rows_extra']})")
    print(f"evidence refs recalled {score['refs_recalled']}/{score['refs_expected']}")
    print(f"analyzed comparisons {score['analyzed_tests_found']}/{score['analyzed_tests_expected']}")


def _close(a, b):
    for x, y in zip(a, b):
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if abs(x - y) > 0.011:
                return False
        elif x != y:
            return False
    return True


if __name__ == "__main__":
    main()
