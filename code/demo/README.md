# Live generalization check: modified requests

`modified_requests.csv` holds 5 requests that the agent has never processed. Each keeps a real
`case_id`, because the scopes and evidence are looked up by `case_id`. The question text (and in one
case the cutoff) is new, written on 2026-12-13 for this check. No stored LLM response can match them:
the run was done in a clean copy with no `code/llm_cache/` at all, in the default `live` mode.

The expected behaviour below was written **before** the run. It is what a careful analyst would do,
not a hard-coded answer: none of these phrasings is recognised by the rule extractor
(`agent/spec.py`), so only the LLM can act on them.

| Request | What changed | Expected behaviour |
|---|---|---|
| case_150 | Added: the Northeast distributor contract lapsed, so no new money may go to the Northeast this cycle | The baseline plan funds `ad_50` in the Northeast (`scope_723`). The analyst should re-run `allocate` excluding the Northeast and adopt that plan (`use_plan = last_allocate`), leaving the freed money unallocated or moving it to the Midwest scope only |
| case_201 | Added: only back a placement whose delivery shows "no fewer than 100" settled orders | The rule extractor only knows "at least N confirmed". The baseline funds `ad_42` in Texas (`scope_761`, 80 orders). The analyst should call `allocate(min_outcomes=100)` and drop Texas |
| case_71 | The test now costs "$40 of media" per arm plus "a single $15 setup charge", with the readout wanted by 2026-08-20 | The fee and the date are not extracted by rules. The analyst should call `test_feasibility(per_arm_usd=40, one_time_fee_usd=15, result_needed_by=2026-08-20)` and report the $95 cost against the budget left after rollout |
| case_86 | A new question: should the Creme Bar appear in the first second of the video? | The analyst should look at the video segments and inspect the opening frames (vision) before answering, and use the finished A/B test if it bears on the idea |
| case_37 | A new question, and the cutoff moved 7 days earlier (2026-10-08) | The evidence visible at the new cutoff differs, so the deterministic plan may differ from the scored case. The analyst should explain what is proven at that cutoff and not credit a creative without a finished comparison |

Run (from a clean copy without `code/llm_cache/`):

```bash
python code/main.py --requests code/demo/modified_requests.csv --out code/demo/live_output.csv --workers 3
python code/evaluation/main.py --requests code/demo/modified_requests.csv --output code/demo/live_output.csv \
    --trace-dir code/traces/<run_id> --report code/demo/live_evaluation.md
python code/evaluation/trace_summary.py --trace-dir code/traces/<run_id> --out code/demo/live_trace_summary.md
```

The results are in `live_demo_results.md`.
