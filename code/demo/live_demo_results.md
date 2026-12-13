# Live generalization check: results

Run `20261213T033138` on 2026-12-13, 02:31:35–02:35:11 UTC (3 min 36 s), with 3 workers. The setup:
- a clean copy of the repository (committed plus non-ignored files);
- no `code/llm_cache/` and no `.env` in the copy (keys came from the environment);
- the default `live` mode;
- the 5 modified requests in `modified_requests.csv`, whose expected behaviour was written beforehand in `README.md`.

Raw evidence:
- `trace_20261213T033138/` holds every model call (`llm_calls.jsonl`) and every agent step and tool result (`cases.jsonl`).
- `live_trace_summary.md` is a readable version of those traces.
- `live_output.csv` is the output, `live_evaluation.md` the evaluator's verdicts, and `live_run.txt` the run log.

## Numbers

| | Value |
|---|---|
| Requests completed | 5 of 5, 0 failed |
| Live API calls | 18: 13 analyst steps and 5 vision calls. 0 stored responses were used |
| Models | NVIDIA Nemotron Ultra 8; OpenRouter Nemotron Ultra (free) 5; Gemini 3.5 Flash-Lite 5 (1 analyst step and 4 vision) |
| Fallbacks | 5 of 18 calls (28%), mostly after NVIDIA per-minute rate limits |
| Tokens | 59,500 input and 26,189 output (85,689 in total); about 17,100 per request |
| Call latency | median 24.4 s, P95 62.1 s, max 69.9 s |
| LLM time per request | median 102 s (sum of call latencies) |
| Cost | $0.00 (free tiers) |
| Evaluator, with the contradiction check added after this run | 3 PASS, 0 WARN, **2 FAIL** |

## Against the expectations written beforehand

| Request | The LLM's own investigation (from the trace) | Applied to the plan? | Verdict |
|---|---|---|---|
| case_86: should the bar appear in the first second? | Chose `inspect_creative(ad_208, 0–1 s)` and `get_video_segments(ad_208)`. It saw a generic Hershey's bar and 0.31 CTA clicks per 100 playbacks in the first second. It then inspected ad_209's first second (the Salted Caramel Creme bar with its name on screen) and opened `ab-test_86`. It concluded that the idea had already been tested and lost: $7.84 vs $10.55 per outcome. | Plan unchanged, which was correct | **Met.** Its own tool choices, two vision calls on the exact window, and a conclusion drawn from the finished test |
| case_71: the test now has a $15 setup charge and a readout date | Chose `get_ab_test`, `inspect_creative` ×2, `get_video_segments` ×2, then `test_feasibility(per_arm_usd=40, one_time_fee_usd=15, result_needed_by=2026-08-20)`. | Cost $95 recorded against $0 left after rollout (`fits_budget: false`); estimated result 2026-07-30 (`fits_deadline: true`) | **Met.** The fee and the date were read only by the LLM. The rationale does not mention that the test does not fit the budget; that appears only in `comparisons_json` |
| case_37: cutoff moved 7 days earlier, new question | Chose `get_report_history` for all 3 placements. It confirmed the outcome reports were dated before the new cutoff and refused the deck's credit claim. | Plan from the evidence at the new cutoff | **Met** |
| case_150: no money may go to the Northeast | Saw the constraint in round 1. In round 2 it called `allocate(exclude=[ad_50/scope_723, ad_51/scope_723])`, but put `use_plan` inside the tool arguments, so the tool rejected the call. In round 3 tools are not allowed, so it finished with the rationale "Do not fund ad_50 in the Northeast". | **No.** `allocations_json` still books $62 to ad_50 in the Northeast | **Failed:** the written decision contradicts the plan |
| case_201: only placements with no fewer than 100 settled orders | Saw the constraint in round 1 ("ad_42 TX (80 outcomes) does not [qualify]") and read the report histories. In round 2 it called no tool and gave no answer. In round 3 it had to finish without tools, and wrote "Do not fund ad_42 in Texas". | **No.** `allocations_json` still books $35 to ad_42 in Texas | **Failed:** the same contradiction |

## What this shows

1. **The model's work is genuine and differs by request.** It chose different tools for each question, read their results, and adjusted its next step. Examples: inspecting the second creative after seeing the first, and pricing the test after reading its terms. It also reached the right conclusions on all 5 requests, including both new constraints.
2. **Decisions that require a new plan are not reliably applied.** A new plan only takes effect when three things happen in the same run:
   - the model calls `allocate` with valid arguments;
   - that happens before the last round, because tools are disabled in the final round;
   - the model finishes with `use_plan = "last_allocate"`.

   Both requests here that needed a new plan missed one of those steps. The submitted 500-case run has the same failure once (case_236): there `allocate` excluded ad_12, the rationale describes the result, but the plan was not adopted. Python still guarantees every booked plan is valid (budget, caps, eligibility), but in these cases the booked plan is not the one the model decided on.
3. **The evaluator missed this before.** It passed both contradictions. The new check in `code/evaluation/main.py` (`NOT_FUND` / `NOT_FUNDED`) now marks such rows FAIL: 2 of the 5 here, and 1 of the submitted 500 (case_236).

## Explicit errors instead of substitutes (also run on 2026-12-13)

| Situation | Result | Log |
|---|---|---|
| Live mode with no API keys | exit 1; `RuntimeError: no configured model can serve task 'agent': no usable API key or model (set one of [...] in .env ...)`; only a header-only `*.partial.csv` is written | `error_no_keys.txt` |
| Replay mode with no stored response | exit 1; `StoredResponseMissing: --llm-mode replay: no stored response for task 'agent' of case_36 ...` | `error_replay_miss.txt` |
| Live mode with every provider's daily quota marked as used up | exit 1; `AllQuotasExhausted: no free-tier model left today for task 'agent'`; 0 API calls; the remaining cases were not started | `error_quota_exhausted.txt` |
| Persistent provider errors | `ProviderUnavailable` after max(6, 3 × candidate models) errors, or after 15 minutes for one call | unit tests `BoundedRetryTests` |
