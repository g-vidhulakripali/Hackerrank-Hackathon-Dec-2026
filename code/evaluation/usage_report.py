"""Build evaluation/usage_report.md from a run's traces.

Counts every model call that produced a stored response used by the run. Calls made in this run
are read from <trace_dir>/llm_calls.jsonl; responses replayed from code/llm_cache/ are attributed
to the provider/model and token counts recorded when they were first generated, so the report
covers the full set of model calls behind output.csv even when the run resumed across sessions.

Usage: .venv/Scripts/python code/evaluation/usage_report.py --trace-dir code/traces/<run_id>
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "code" / "llm_cache"
PROVIDERS = ROOT / "code" / "config" / "providers.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace-dir", type=Path, required=True)
    ap.add_argument("--report", type=Path, default=ROOT / "code" / "evaluation" / "usage_report.md")
    args = ap.parse_args()

    summary = json.loads((args.trace_dir / "run_summary.json").read_text(encoding="utf-8"))
    n = summary["requests"]
    calls = [json.loads(line) for line in open(args.trace_dir / "llm_calls.jsonl", encoding="utf-8")]

    # Each distinct stored response counts once (a reused creative description serves many cases).
    seen, rows = set(), []
    invalid = defaultdict(int)
    for c in calls:
        if c.get("skipped"):
            continue
        if c.get("invalid_json"):  # a real call whose reply failed the schema: its tokens were still spent
            invalid[(c.get("provider"), c.get("model"))] += 1
            rows.append({"task": c["task"], "provider": c.get("provider", "?"), "model": c.get("model", "?"),
                         "in": c.get("input_tokens", 0), "out": c.get("output_tokens", 0),
                         "think": c.get("thinking_tokens", 0), "fresh": True})
            continue
        if (c["task"], c["key"]) in seen:
            continue
        seen.add((c["task"], c["key"]))
        if c.get("cache_hit"):
            stored = CACHE / c["task"] / f"{c['key']}.json"
            meta = json.loads(stored.read_text(encoding="utf-8"))["meta"] if stored.exists() else c
        else:
            meta = c
        rows.append({"task": c["task"], "provider": meta.get("provider", "?"), "model": meta.get("model", "?"),
                     "in": meta.get("input_tokens", 0), "out": meta.get("output_tokens", 0),
                     "think": meta.get("thinking_tokens", 0), "fresh": not c.get("cache_hit")})

    agg = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0, "think": 0, "fresh": 0})
    by_task = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0})
    for r in rows:
        a = agg[(r["provider"], r["model"])]
        a["calls"] += 1
        a["in"] += r["in"]
        a["out"] += r["out"]
        a["think"] += r["think"]
        a["fresh"] += r["fresh"]
        t = by_task[r["task"]]
        t["calls"] += 1
        t["in"] += r["in"]
        t["out"] += r["out"]
    for (p, m), k in invalid.items():
        agg[(p, m)]["invalid_retries"] = k
    tot_calls = sum(a["calls"] for a in agg.values())
    tot_in = sum(a["in"] for a in agg.values())
    tot_out = sum(a["out"] for a in agg.values())
    tot = tot_in + tot_out
    cfg = json.loads(PROVIDERS.read_text(encoding="utf-8"))

    lines = ["# Token usage and cost", "",
             f"Run: `{args.trace_dir.name}` over {n} requests (LLM mode `{summary['llm_mode']}`).", "",
             "All model calls used free tiers only (no paid plans, no local models), so the billed cost is "
             "**$0.00**. Output tokens include visible output; reasoning tokens reported by the provider are "
             "listed separately where available. Calls whose reply failed the schema (and were retried on another "
             "model) are included in the call and token counts, because their tokens were spent.", "",
             "## Totals", "",
             f"- Model calls behind the outputs: **{tot_calls}** ({sum(a['fresh'] for a in agg.values())} made in "
             f"this run, the rest replayed from stored responses of earlier runs)",
             f"- Input tokens: **{tot_in:,}**; output tokens: **{tot_out:,}**; total: **{tot:,}**",
             f"- Average per request: {tot / max(n, 1):,.0f} tokens, {tot_calls / max(n, 1):.2f} calls",
             "- Estimated cost: **$0.00** total, **$0.00** per request (free tiers)",
             "", "## By provider and model", "",
             "| Provider | Model | Calls | Input tokens | Output tokens | Reasoning tokens | of which schema-invalid replies | Cost (USD) |",
             "|---|---|---|---|---|---|---|---|"]
    for (p, m), a in sorted(agg.items(), key=lambda kv: -kv[1]["calls"]):
        lines.append(f"| {p} | `{m}` | {a['calls']} | {a['in']:,} | {a['out']:,} | {a['think']:,} | "
                     f"{a.get('invalid_retries', 0)} | 0.00 |")
    lines += ["", "## By task", "", "| Task | Calls | Input tokens | Output tokens | Purpose |", "|---|---|---|---|---|"]
    purpose = {"agent": "analyst loop: choose tools, read their results, decide, and write the final answer",
               "agent_finish": "finish-only call when the analyst used all rounds without a final answer",
               "agent_correct": "correction after Python's answer check found a mismatch (at most 2 per case)",
               "classify_definitions": "read report measurement definitions: how far each count can be trusted",
               "classify_assignments": "read A/B assignment notes: clean, contaminated or unclear",
               "observe": "vision: describe an ad image or time-labelled video frames"}
    for task, t in sorted(by_task.items()):
        lines.append(f"| {task} | {t['calls']} | {t['in']:,} | {t['out']:,} | {purpose.get(task, '')} |")
    lines += ["", "## Free-tier limits relied on", "",
              "Limits are the conservative values in `code/config/providers.json`; the router stays under them "
              "with a safety margin and falls back between providers.", ""]
    for name, p in cfg["providers"].items():
        state = "enabled" if p.get("enabled") else "disabled"
        lines.append(f"- **{name}** ({state}): {p.get('note', '')}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.report}: {tot_calls} calls, {tot:,} tokens")


if __name__ == "__main__":
    main()
