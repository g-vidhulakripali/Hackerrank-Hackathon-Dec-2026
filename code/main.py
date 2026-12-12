"""Run the campaign allocation agent over a request file and write output.csv.

Examples (from the repository root):
  .venv/Scripts/python code/main.py                       # 500 scored requests -> output.csv
  .venv/Scripts/python code/main.py --samples --out code/sample_run.csv
  .venv/Scripts/python code/main.py --llm-mode offline    # no API calls; template wording on cache misses

LLM modes: replay (default; stored responses, API only on a miss), refresh, offline.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent.data import DATASET_DIR, REPO_ROOT, Store, read_requests  # noqa: E402
from agent.llm import GeminiClient  # noqa: E402
from agent.pipeline import COLUMNS, run_case, to_csv_row  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=Path, default=DATASET_DIR / "marketing_requests.csv")
    ap.add_argument("--samples", action="store_true", help="use dataset/sample_marketing_requests.csv")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "output.csv")
    ap.add_argument("--llm-mode", choices=["replay", "refresh", "offline"], default="replay")
    ap.add_argument("--cases", nargs="*", help="only these case_ids")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    req_path = DATASET_DIR / "sample_marketing_requests.csv" if args.samples else args.requests
    requests = read_requests(req_path)
    if args.cases:
        requests = [r for r in requests if r["case_id"] in set(args.cases)]

    run_id = time.strftime("%Y%m%dT%H%M%S")
    trace_dir = REPO_ROOT / "code" / "traces" / run_id
    trace_dir.mkdir(parents=True, exist_ok=True)
    store = Store()
    llm = GeminiClient(mode=args.llm_mode, trace_path=trace_dir / "llm_calls.jsonl")

    def work(req):
        row, trace = run_case(store, llm, req)
        return req["case_id"], row, trace

    results = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for case_id, row, trace in pool.map(work, requests):
            results[case_id] = (row, trace)

    with open(trace_dir / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for req in requests:
            row, trace = results[req["case_id"]]
            fh.write(json.dumps({"case_id": req["case_id"], "trace": trace, "output": row},
                                ensure_ascii=False, default=str) + "\n")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for req in requests:  # keep the request file's order
            writer.writerow(to_csv_row(results[req["case_id"]][0]))

    usage = llm.usage
    summary = {"run_id": run_id, "requests": len(requests), "llm_mode": args.llm_mode, "model": llm.model,
               "api_calls": usage.calls, "cache_hits": usage.cache_hits, "input_tokens": usage.input_tokens,
               "output_tokens": usage.output_tokens, "thinking_tokens": usage.thinking_tokens,
               "by_task": usage.by_task,
               "rows_with_problems": sum(1 for r in results.values() for t in r[1]
                                         if t.get("step") == "validate" and t["problems"])}
    (trace_dir / "run_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"wrote {args.out} and traces in {trace_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
