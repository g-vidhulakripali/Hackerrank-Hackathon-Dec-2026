"""Readable per-case summary of an agent run's traces: what the LLM decided at each step.

For each case: the deterministic baseline plan, every analyst round (the model's own notes and the
tools it chose, with their arguments and a short result), whether it adopted a re-allocated plan,
the final allocation, and the model calls behind it (provider, model, latency, tokens, timestamps).

Usage: python code/evaluation/trace_summary.py --trace-dir code/traces/<run_id> --out summary.md
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def short(text: str, n: int = 260) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    calls = defaultdict(list)
    for line in open(args.trace_dir / "llm_calls.jsonl", encoding="utf-8"):
        c = json.loads(line)
        calls[c["case_id"]].append(c)
    summary = json.loads((args.trace_dir / "run_summary.json").read_text(encoding="utf-8"))

    out = [f"# Trace summary: run `{args.trace_dir.name}`", "",
           f"LLM mode `{summary['llm_mode']}`; {summary['requests']} requests; {summary['api_calls']} live API calls; "
           f"{summary['cache_hits']} stored responses reused; {summary['input_tokens']:,} input and "
           f"{summary['output_tokens']:,} output tokens; failed cases: {summary['failed_cases'] or 'none'}.", ""]
    for line in open(args.trace_dir / "cases.jsonl", encoding="utf-8"):
        case = json.loads(line)
        cid, trace, row = case["case_id"], case["trace"], case["output"]
        out += [f"## {cid}", ""]
        base = next((s for s in trace if s.get("step") == "baseline"), None)
        if base:
            out.append(f"- **Deterministic baseline plan:** {base['plan'] or 'nothing funded'}")
        hints = next((s["hints"] for s in trace if s.get("step") == "tool_hints"), {})
        if hints:
            out.append(f"- **Evidence available to look up:** " + "; ".join(f"{k} {v}" for k, v in hints.items() if v))
        for s in trace:
            if s.get("step") == "agent" and "round" in s:
                tools = ", ".join(f"{t['name']}({json.dumps(t['args'], ensure_ascii=False)})" for t in s.get("tool_calls", []))
                done = " → **final answer**" if s.get("finished") else ""
                out.append(f"- **Round {s['round']} (LLM):** notes: \"{short(s.get('notes', ''))}\"; "
                           f"tools chosen: {tools or 'none'}{done}")
            elif s.get("step") == "tool_result":
                out.append(f"  - tool `{s['name']}` → {short(s['result'], 220)}")
            elif s.get("step") == "agent" and s.get("plan_choice"):
                out.append(f"- **LLM adopted its re-allocated plan** (excluded: {s.get('excluded')}; "
                           f"optimizer certificate {s.get('certificate')})")
            elif s.get("step") == "error":
                out.append(f"- **ERROR:** {s['error']}")
        if row:
            out.append(f"- **Final allocation:** {json.dumps(row['allocations_json'], ensure_ascii=False)}; "
                       f"unallocated ${row['unallocated_budget_usd']}")
            props = [c for c in row["comparisons_json"] if c.get("status") == "proposed"]
            for p in props:
                extra = {k: p[k] for k in ("estimated_cost_usd", "available_for_test_usd", "fits_budget",
                                           "estimated_result_date", "fits_deadline") if k in p}
                out.append(f"- **Proposed test:** arms {p['arms']}; varied {p['varied']}; {extra}")
            out.append(f"- **Rationale (LLM):** {short(row['rationale'], 700)}")
        cl = calls.get(cid, [])
        if cl:
            out += ["", "| Task | Provider:model | Live call | Latency s | Input tok | Output tok | At | Note |",
                    "|---|---|---|---|---|---|---|---|"]
            for c in cl:
                note = "schema-invalid reply, retried elsewhere" if c.get("invalid_json") else \
                    (f"fallback after {c['fallbacks']}" if c.get("fallbacks") else "")
                out.append(f"| {c['task']} | {c.get('model_ref', '?')} | {'no (stored)' if c.get('cache_hit') else 'yes'} | "
                           f"{c.get('latency_s', '')} | {c.get('input_tokens', 0)} | {c.get('output_tokens', 0)} | "
                           f"{c.get('at', '')} | {note} |")
        out.append("")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
