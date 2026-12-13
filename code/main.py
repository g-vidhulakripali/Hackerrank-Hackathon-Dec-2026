"""Run the campaign allocation agent over a request file and write output.csv.

Examples (from the repository root):
  .venv/Scripts/python code/main.py                        # live: 500 scored requests -> output.csv
  .venv/Scripts/python code/main.py --samples --out code/sample_run.csv
  .venv/Scripts/python code/main.py --llm-mode resume      # finish a run that stopped on free-tier quotas
  .venv/Scripts/python code/main.py --llm-mode replay      # reproduce a finished run from stored responses

LLM modes (see agent/llm.py):
  live   (default) every model call goes to a live API; responses are stored for later replay
  resume reuse stored responses where present, call the APIs for the rest
  replay stored responses only, no keys or network; a missing response fails the case
A case whose model calls fail is reported as failed; no answer is ever substituted for a model's.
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
from agent.llm import MODES, AllQuotasExhausted, LLMClient  # noqa: E402
from agent.pipeline import COLUMNS, run_case, to_csv_row  # noqa: E402
from agent.semantics import label_texts  # noqa: E402


def probe(llm: LLMClient) -> int:
    """Resolve models from each provider and make one tiny JSON call per resolved model."""
    from pydantic import BaseModel

    class Ping(BaseModel):
        ok: bool

    router = llm.router
    print("resolved models:", json.dumps(router.status()["models"], indent=1))
    for note in router.resolve_notes:
        print("note:", note)
    for ref, m in sorted(router.models.items()):
        provider = ref.split(":")[0]
        try:
            res = router.adapters[provider].generate(m["id"], "Answer with JSON.", ['Return {"ok": true}.'],
                                                     Ping.model_json_schema(), 400, None)
            print(f"OK    {ref:28s} {m['id']}  -> {res.text[:40]}")
        except Exception as exc:  # report and continue
            print(f"FAIL  {ref:28s} {m['id']}  -> {type(exc).__name__}: {str(exc)[:120]}")
    print("disabled:", router.state["disabled"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=Path, default=DATASET_DIR / "marketing_requests.csv")
    ap.add_argument("--samples", action="store_true", help="use dataset/sample_marketing_requests.csv")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "output.csv")
    ap.add_argument("--llm-mode", choices=MODES, default="live")
    ap.add_argument("--cases", nargs="*", help="only these case_ids")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--probe", action="store_true", help="check provider keys and models, then exit")
    ap.add_argument("--quota-status", action="store_true", help="print today's usage per provider/model and exit")
    args = ap.parse_args()
    if args.probe or args.quota_status:
        llm = LLMClient(mode="live")
        if args.probe:
            return probe(llm)
        print(json.dumps(llm.router.status(), indent=1))
        return 0

    req_path = DATASET_DIR / "sample_marketing_requests.csv" if args.samples else args.requests
    requests = read_requests(req_path)
    if args.cases:
        requests = [r for r in requests if r["case_id"] in set(args.cases)]

    run_id = time.strftime("%Y%m%dT%H%M%S")
    trace_dir = REPO_ROOT / "code" / "traces" / run_id
    trace_dir.mkdir(parents=True, exist_ok=True)
    store = Store()
    llm = LLMClient(mode=args.llm_mode, trace_path=trace_dir / "llm_calls.jsonl")
    stop = {"reason": None}

    # The LLM reads the data's free-text fields that decide which evidence counts (measurement definitions,
    # A/B assignment notes) before any case runs. A failure here stops the run with an explicit error.
    try:
        store.labels = label_texts(store, llm, requests)
    except Exception as exc:
        (trace_dir / "run_summary.json").write_text(json.dumps(
            {"run_id": run_id, "requests": len(requests), "llm_mode": args.llm_mode, "failed_cases": [r["case_id"] for r in requests],
             "failure_reasons": [f"text labelling failed: {type(exc).__name__}: {str(exc)[:300]}"]}, indent=1), encoding="utf-8")
        print(f"FAILED before any case: the LLM could not label the data's text fields: {type(exc).__name__}: {exc}")
        return 1
    with open(trace_dir / "text_labels.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"measurement_definitions": store.labels.definitions,
                   "assignment_notes": store.labels.assignments}, fh, ensure_ascii=False, indent=1)

    def work(req):
        if stop["reason"]:
            return req["case_id"], None, [{"step": "error", "error": "skipped: " + stop["reason"]}], RuntimeError(stop["reason"])
        try:
            row, trace = run_case(store, llm, req)
            return req["case_id"], row, trace, None
        except AllQuotasExhausted as exc:  # no model left (quotas or persistent provider errors): stop new cases
            stop["reason"] = f"{type(exc).__name__}: {exc}"
            return req["case_id"], None, [{"step": "error", "error": str(exc)[:500]}], exc
        except Exception as exc:  # keep going; stored replies make a rerun resume where this stopped
            return req["case_id"], None, [{"step": "error", "error": f"{type(exc).__name__}: {exc}"[:500]}], exc

    results, failures = {}, {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for case_id, row, trace, exc in pool.map(work, requests):
            if exc is None:
                results[case_id] = (row, trace)
            else:
                failures[case_id] = (trace, exc)

    with open(trace_dir / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for req in requests:
            row, trace = results.get(req["case_id"], (None, failures.get(req["case_id"], ([],))[0]))
            fh.write(json.dumps({"case_id": req["case_id"], "trace": trace, "output": row},
                                ensure_ascii=False, default=str) + "\n")
    # A complete run writes --out; an incomplete one writes only a .partial.csv so output.csv is never
    # a mix of model-written and fallback rows.
    out_path = args.out if not failures else args.out.with_suffix(".partial.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for req in requests:  # keep the request file's order
            if req["case_id"] in results:
                writer.writerow(to_csv_row(results[req["case_id"]][0]))

    usage = llm.usage
    summary = {"run_id": run_id, "requests": len(requests), "llm_mode": args.llm_mode,
               "api_calls": usage.calls, "cache_hits": usage.cache_hits, "input_tokens": usage.input_tokens,
               "output_tokens": usage.output_tokens, "thinking_tokens": usage.thinking_tokens,
               "by_task": usage.by_task, "by_model": usage.by_model,
               "rows_with_problems": sum(1 for r in results.values() for t in r[1]
                                         if t.get("step") == "validate" and t["problems"])}
    summary["failed_cases"] = sorted(failures)
    summary["failure_reasons"] = sorted({f"{type(e).__name__}: {str(e)[:160]}" for _, e in failures.values()})
    (trace_dir / "run_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"wrote {out_path} and traces in {trace_dir}")
    if failures:
        print(f"INCOMPLETE: {len(failures)} case(s) failed (see failure_reasons); no output for them was "
              f"written to {args.out.name}. Rerun with --llm-mode resume to keep the answers already stored.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
