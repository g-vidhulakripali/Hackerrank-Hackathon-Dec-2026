"""Side-by-side review of a run's wording against the worked sample plans.

Writes a Markdown report and prints a summary. Flags numbers in model-written text that do not
appear in the row's computed fields or the request (possible invented figures).

Usage: .venv/Scripts/python code/analysis/review_wording.py code/sample_run_live.csv code/analysis/sample_review.md
"""
import csv
import json
import re
import sys
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"
NUM = re.compile(r"(?<![\w.])\$?(\d+(?:,\d{3})*(?:\.\d+)?)%?")


def load(path):
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["case_id"]: r for r in csv.DictReader(fh)}


def numbers(text: str) -> set[str]:
    out = set()
    for m in NUM.finditer(text or ""):
        v = float(m.group(1).replace(",", ""))
        out.add(f"{v:g}")
    return out


def allowed_numbers(row: dict, req: dict) -> set[str]:
    pool = set()
    for col in ("allocations_json", "decision_metrics_json", "evidence_refs_json", "unallocated_budget_usd"):
        pool |= numbers(row[col])
    for comp in json.loads(row["comparisons_json"]):
        if comp["status"] == "analyzed":
            arms = comp.get("arm_results", [])
            pool |= numbers(json.dumps(arms))
            counts = [a.get("qualifying_outcomes") for a in arms if a.get("qualifying_outcomes") is not None]
            pool |= {f"{abs(x - y):g}" for x in counts for y in counts}
            continue
        for k in ("estimated_cost_usd", "available_for_test_usd"):
            if comp.get(k) is not None:
                pool.add(f"{float(comp[k]):g}")
    pool |= numbers(req["question"]) | numbers(req["budget_usd"]) | numbers(req["secondary_limit_pct"])
    pool |= numbers(req["as_of"]) | numbers(req["decision_deadline"])
    # Derived values the composer may legitimately state: rounded rates/costs and simple differences.
    extra = set()
    vals = [float(x) for x in pool if len(x) < 10]
    for v in vals:
        extra |= {f"{round(v, 1):g}", f"{round(v):g}", f"{round(v, 2):g}"}
    return pool | extra


def main():
    run, worked = load(sys.argv[1]), load(DATASET / "sample_output.csv")
    reqs = load(DATASET / "sample_marketing_requests.csv")
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    lines = ["# Live sample run: wording review", ""]
    flagged_cases = 0
    for cid, req in reqs.items():
        r, w = run.get(cid), worked[cid]
        if r is None:
            continue
        prose = r["rationale"] + " " + " ".join(
            json.dumps(c) for c in json.loads(r["comparisons_json"]) if c["status"] != "analyzed" or True)
        prose += " " + r["creative_recommendations_json"]
        unexplained = sorted(numbers(prose) - allowed_numbers(r, req), key=lambda s: float(s))
        unexplained = [u for u in unexplained if float(u) not in (0, 1, 2, 100) and not (1900 < float(u) < 2100)]
        flagged_cases += bool(unexplained)
        lines += [f"## {cid}", "", f"**Question:** {req['question']}", "",
                  f"**Agent allocation:** `{r['allocations_json']}` (unallocated {r['unallocated_budget_usd']})", "",
                  f"**Agent rationale:** {r['rationale']}", "",
                  f"**Worked rationale:** {w['rationale']}", ""]
        for label, col in (("Agent", r), ("Worked", w)):
            for c in json.loads(col["comparisons_json"]):
                body = c.get("finding") or c.get("decision_rule")
                lines.append(f"- {label} {c['status']} test {c.get('comparison_id') or ''}: arms {c['arms']}; "
                             f"varied {c['varied']}; {body}")
            for c in json.loads(col["creative_recommendations_json"]):
                lines.append(f"- {label} creative: {c.get('element')} @ {c.get('reference')}: {c.get('proposed_change')}")
        if unexplained:
            lines.append(f"- **Numbers to check (not found in computed fields):** {unexplained}")
        lines.append("")
    if out_path:
        out_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"cases with numbers to check: {flagged_cases}/{len(reqs)}")
    if out_path:
        print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
