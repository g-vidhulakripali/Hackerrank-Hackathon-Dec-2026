# Technical report: campaign allocation agent

**Date:** 2026-12-13.
**Run assessed:** final `output.csv`, produced by trace `code/traces/20261213T052916`.
**Previous submission:** kept as `output.previous.csv`.

How the figures were obtained:
- Every number comes from a command run on 2026-12-13, from the run traces, or from the source code (cited by file and function).
- The score in section 10 is my own rubric. HackerRank's scoring is not public, so no figure here predicts the official score.

## 1. Verdict

**CONDITIONALLY READY.** All four mandatory requirements on the challenge page are met with evidence (section 2). The conditions are about packaging, which you are handling (section 11), and accepting the quality limits listed in section 12.

| | Result |
|---|---|
| Completion | 500 of 500 requests, 0 failed cases, live LLM calls on free tiers only ($0) |
| Reproducibility | Strict replay (`--llm-mode replay`, no keys, no network) reproduces `output.csv` byte for byte: 0 API calls, 10.5 s, 122 MB peak memory |
| Output contract | Header exact; 500 IDs matching the request file; LF line endings; compact JSON arrays of objects; every budget reconciles |
| Internal evaluator | **383 PASS, 115 WARN, 2 FAIL.** Self-written. One FAIL is a known evaluator false positive; the other is a real unresolved answer-versus-plan mismatch |
| Worked samples (live, separate run) | 36/37 allocations match HackerRank's worked plans; 270/270 metric rows; tests 7/7; creatives 7/7 (+3 unrequested); 33 PASS, 4 WARN, 0 FAIL |
| Offline tests | 66 test runs pass (unit, integration with a scripted LLM, media); a few router tests run twice through class inheritance |

## 2. Mandatory requirements

Sources: the challenge page (read in the browser on 2026-12-13) and `problem_statement.md`.

| Requirement | Verdict | Evidence |
|---|---|---|
| Read the provided CSV files and local media files | PASS | `data.read_requests`, `data.Store` (9 SQLite tables, briefs). Media is read by `llm.MediaPart.frames` (OpenCV/PIL). Integration tests show that changing a request's budget or a SQLite value changes the output (`InputConsumptionTests`) |
| Produce `output.csv` with the exact schema | PASS | Independent check: header matches `dataset/output.csv`, 500 rows, 0 non-compact or non-array cells, 0 CRLF, 0 unreconciled budgets |
| Include an evaluation workflow | PASS | `code/evaluation/main.py` (one verdict per case, with reasons and steps), `usage_report.py`, `trace_summary.py`; the samples are compared against the worked plans |
| No hard-coded test labels or file-specific answers | PASS | No case, ad, scope or brand IDs in `code/agent/`. Rule and keyword interpretation of requests and data text was removed (section 5) |
| "Avoid having just deterministic or regex based code" | PASS | The LLM reads every request and states its constraints, labels the data's free-text fields, picks tools, and writes every finding, test and creative brief. A VLM reads images and video frames. Python keeps calculation, optimization and validation (section 4) |
| Encouraged: VLMs, LLMs, structured prompting, evaluation pipelines, model comparison | Done | Schema-constrained replies for every LLM task; a vision path; an evaluator; per-model verdict tables and a live four-model reasoning comparison (section 9) |
| Agent tools: brief, performance, creatives; comparisons used or proposed | PASS | 11 tools in `analyst.Toolbox` |
| Evaluator checks evidence, comparisons and limits | PASS | `evaluation/main.py: review` |
| `usage_report.md` with models, calls, tokens, cost | PASS | Regenerated for the final run; it now also counts schema-invalid attempts |
| No keys in submission files | PASS | `.env` is git-ignored; the key-pattern scan was clean; the router stores only SHA-256 fingerprints of keys |

## 3. Architecture

The agent is a custom loop in plain Python. No agent framework is used; why is in section 3.2.

```mermaid
flowchart TD
    A[marketing_requests.csv<br/>SQLite tables, briefs, media] --> B[LLM: semantics.label_texts<br/>report trust and A/B assignment labels]
    B --> C[Python: evidence.build<br/>cutoff, trusted snapshot, effective caps, clean pooling]
    C --> D[Python: allocator.allocate<br/>gates + greedy, certified by MILP]
    D --> E[Python: pipeline.facts_for<br/>fact sheet + tool hints]
    E --> F{LLM analyst round<br/>max 3}
    F -- plan_constraints --> G[Python: spec.validate_constraints<br/>verbatim quote / visible record / IDs]
    G --> D2[Python: allocator.allocate<br/>booked plan]
    D2 -- shown next round --> F
    F -- tool calls max 5 --> H[Toolbox: schema-checked args]
    H -- inspect_creative --> V[VLM: image or time-labelled frames]
    H -- results --> F
    F -- final answer --> I[Python: analyst.check_answer<br/>funded_options = booked plan? IDs real? tests analyzed?]
    I -- problems --> J[LLM: correction, max 2]
    J --> I
    I --> K[Python: pipeline.run_case + validate<br/>numbers from code, text from LLM]
    K --> L[output.csv + traces]
    L --> M[Evaluator: independent recomputation]
```

### 3.1 Who controls what

| Step | Controlled by | Bounded or checked by |
|---|---|---|
| Which reports are trustworthy and which A/B deliveries are contaminated | LLM (`semantics.py`) | Schema with one label per index, one retry, then an explicit error; the evaluator's rule-based reading is a different method |
| What the request asks; which constraints the client states | LLM analyst (`plan_constraints`) | `spec.validate_constraints`: verbatim quote, number inside the quote, IDs in the case, cited record visible and about that option |
| Which tools to call and which frames to look at | LLM analyst | At most 3 rounds of 5 calls; pydantic argument schemas with explicit errors |
| When to stop | LLM analyst | Finish-only call after the round limit |
| Budget amounts | Python optimizer under the accepted constraints | MILP certificate; `validate()`; the evaluator |
| Interpreting A/B results; proposed tests, creative briefs, rationale | LLM analyst | `check_answer`, then at most 2 corrections; the evaluator |

### 3.2 Why no framework

The loop is about 150 lines (`analyst.investigate`):
- **State** is a small dict: accepted and rejected constraints, the booked plan, and the history.
- **Tools** are methods with pydantic argument schemas.
- **Termination** is a round limit plus one finish call.
- **Tracing:** every step is written to `cases.jsonl`.

Free-tier models are called through JSON-mode requests rather than native function calling, because several of the free models do not support function calling reliably.

The failures found in this project needed a different fix:
- **Decisions not reaching the plan:** fixed by a contract in which the model states constraints and Python executes and checks them.
- **Rate limits and outages:** handled by the router.

LangGraph would add graph state, checkpointing and visualization. None of that fixes these failures, so it was not added. Resume-from-stored-answers already provides checkpointing.

### 3.3 What worked in the 500 run, and what failed

**Worked:**
- **Decision execution:** 27 plans changed through LLM-stated constraints; no contradiction is hidden any more.
- **Router fallback:** 18% of calls fell back to another model, with no failed case.
- **Resume-from-stored-answers:** it carried the run across my three restarts with no repeated model calls.
- **Exact replay.**

**Failed or added complexity:**
- **Quota-driven routing:** Gemini Flash-Lite answered 81% of cases because stronger models were rate-limited, which made investigation shallow (section 9).
- **Three defects found by running and fixed:**
  - the correction feedback gave no reason why an option could not be booked;
  - two cases inspecting the same video window concurrently overwrote each other's stored answer;
  - the answer check rejected `cost_per_outcome` (underscores).

## 4. LLM and VLM responsibilities

**LLM tasks** (route order in `config/providers.json`; the router takes the first model with quota):
- `classify_definitions`, `classify_assignments`: label the data's free text.
- `agent`, `agent_finish`, `agent_correct`: investigate, state constraints, answer, correct.

**VLM task (`observe`):**
- **Models:** Gemini Flash-Lite and Flash, Gemma 4 31B, NVIDIA Nemotron VL, OpenRouter free vision. Only image-capable models are eligible.
- **Where it runs:** only on the analyst's request (`inspect_creative`), for client and peer ads of the campaign.

**Model-agnostic design:**
- No model ID appears in the agent logic.
- Models are resolved from the providers' live catalogues by pattern.
- Each stored answer records which model produced it.

**Providers on 2026-12-13:**

| Provider | Status |
|---|---|
| NVIDIA | Used |
| Gemini (new key) | Used |
| Cloudflare Workers AI | Used; added today |
| OpenRouter `:free` | Used |
| Mistral | Configured; 402 until the free plan is activated |
| Meta Muse | Not used: not free, as you confirmed |
| OpenAI | Not used: paid |
| Groq, Cerebras | Disabled |

## 5. Image and video workflow

- **Images:** the file itself goes to the VLM as one JPEG, longest side 640 px. There is no caption shortcut.
- **Videos:** frames are read with OpenCV, each preceded by a text label such as `Frame at 00:03.0` (seconds from the start of the original video).
  - A window the analyst chooses, usually from `get_video_segments`, gives 3 frames: just after its start, its middle, and just before its end.
  - The whole video gives up to 6 evenly spaced frames.
  - The VLM returns on-screen text, a description, and a per-frame timeline the analyst can cite.
  - Audio is not analyzed.
- **Getting more visual evidence:** the analyst can call `inspect_creative` again with another window, in the same round or a later one.
- **From pictures to recommendations:** the analyst connects what the VLM saw to segment CTA rates, A/B arm results and placement-approval requirements. In the 500 run, vision evidence drove exclusions such as case_625 (the creative shows "KANGOO VAN", not the required wording) and case_639 (the address shown is in the wrong city).
- **Failure modes:** a missing file is returned to the analyst as an explicit tool error (tested). A model without vision is never selected for `observe`. Unreadable frames raise an error.
- **Proof that descriptions come from pixels:** `code/demo/live_vision.json` (live, Gemma 4 31B) read "$25 mo per line" and "for 4 lines" off the AT&T image; neither appears in that ad's copy in the dataset. Labelled video frames came back with a time-stamped timeline.

## 6. Remaining regular expressions and deterministic logic

| Where | What | Why it stays |
|---|---|---|
| `spec.quoted`, `spec.number_in`, `spec._norm` | Check that the LLM's quote is verbatim and that its number is a whole number in the quote | Validation of grounding, not interpretation |
| `analyst.check_answer` | Decision rule names the primary metric (word list per objective) and the limit's % value | Output-contract check; problems go back to the LLM |
| `analyst.t_get_brief` | Strip markdown symbols from the brief | Formatting |
| `providers.extract_json`, `classify`, header parsing | Extract JSON from replies; classify HTTP errors | Transport |
| `router.resolve` | Model-ID patterns from config | Configuration |
| `evidence`, `allocator`, `report` | Cutoff dates, caps, pooling arithmetic, optimization, metrics | Exact computation belongs in Python |
| **Evaluator** (`evaluation/main.py`) | Keyword heuristics for question intent; its own rule-based reading of report trust, contamination and stated minimums or caps | Deliberately a different method from the agent's LLM reading. Dataset-wording dependent; can raise false WARNs or FAILs |
| `code/analysis/` | Design-time scripts with regex question parsing | Not used by the agent; marked in `code/analysis/README.md`; consider leaving out of `code.zip` |

**Removed today:**
- all regex reading of client requests (`spec.extract_rules`, the creative/test/peer/order flags);
- keyword lists that decided report trust and A/B contamination;
- regex parsing of A/B design text;
- silent post-edits of LLM output (`fix_source`, `guard_rule`).

## 7. Issues, root causes and fixes

| # | Issue | Root cause | Fix |
|---|---|---|---|
| P0 | LLM decisions not reaching the plan (case_236 in the previous submission; 2/2 modified requests) | A three-step adoption protocol (allocate tool, before the tool-free last round, then `use_plan`) | Constraints are part of every reply; Python validates and executes them every round; tools are available in every round; the final answer is checked against the booked plan; at most 2 corrections; unresolved problems are recorded and evaluated, never patched |
| P1 | Regex and keyword interpretation of requests and data | Design | LLM constraint statements with verifiable support; LLM labels for data text |
| P1 | Malformed tool arguments failed silently or were ignored | No argument schemas | pydantic schemas with `extra="forbid"` and explicit errors listing the expected arguments; `scope` made optional where the model kept omitting it |
| P1 | Unbounded retries | The router loop had no cap | `ProviderUnavailable` after max(6, 3 × candidates) errors or 15 minutes |
| P1 | Video frames unlabelled; the full-video prompt called a video "the ad's still" | Prompt and frame code | Time-labelled frames; up to 6 frames for a whole video; separate image and video prompts |
| Found in run | Correction feedback gave no reason; 12 cases stayed mismatched | Message design | Feedback names the gate reason; unresolved cases dropped to 8 (1 FAIL-level) |
| Found in run | Concurrent identical creative inspections overwrote each other; the replay missed case_331 | The cache key is case-independent, and writes raced | One model call per identical input within a run (per-key lock); test added |
| Found in run | The answer check rejected `cost_per_outcome` | Literal match on "cost per" | Underscores and hyphens normalized; regression test |
| Found in run | Replacing the Gemini key did not reset its stored usage | Usage keyed by provider only | Key fingerprints stored; a changed key resets that provider's counts; test |
| Evaluator | False contradictions (hypotheticals, two regions in one sentence, a negation attached to the wrong ad) | Sentence-level heuristic | Clause-level check, conditionals skipped, negations cannot cross another ad ID. One false positive remains (case_138: "London" vs "Greater London") |
| Harness (mine) | 3 gate results lost | Reused case IDs in one request file | Re-run with unique IDs per file |

## 8. Files and functions changed today

| File | Change |
|---|---|
| `code/agent/semantics.py` | New: `label_texts`, `TextLabels`, `texts_for` |
| `code/agent/spec.py` | Rewritten: `PlanConstraints`, `validate_constraints`, `quoted`, `number_in`, `evidence_ids` |
| `code/agent/analyst.py` | Rewritten: `investigate` (state, apply, corrections), `check_answer`, `Toolbox.run` (argument schemas), `t_get_report_history` and `t_get_ad_limits` (optional scope), `reporting_lag` (measured from data) |
| `code/agent/evidence.py` | `select_outcome` and `_pool_group` use LLM labels; keyword lists removed |
| `code/agent/report.py` | `arm_results` uses labels; regex parsers, `best_segment` and template text removed |
| `code/agent/pipeline.py` | `baseline` with no constraints; new `facts_for` and `run_case`; `fix_source` and `guard_rule` removed |
| `code/agent/allocator.py` | `gate` honours validated exclusions |
| `code/agent/language.py` | `FundedOption`; `Composition.funded_options`; `CreativeObservation.moments`; new `observe` prompts; dead interpreter and composer removed |
| `code/agent/llm.py` | Modes live / resume / replay; `StoredResponseMissing`; `MediaPart.frames` and `api_parts`; single model call per identical input; tokens of invalid attempts counted |
| `code/agent/router.py` | Bounded retries; key fingerprints; Cloudflare account placeholder |
| `code/agent/providers.py` | Cloudflare model list; `cloudflare_account_id`; "neurons" treated as a quota error |
| `code/main.py` | Labelling step; modes; explicit failure messages |
| `code/config/` | New routes, Cloudflare provider, Mistral and Muse entries, prompt versions |
| `code/evaluation/main.py` | Constraint re-verification; contradiction check; new trace format; city names removed |
| `code/evaluation/usage_report.py` | Counts invalid attempts; task descriptions |
| `code/evaluation/trace_summary.py` | New |
| `code/tests/` | New: `fakes.py`, `test_core.py`, `test_integration.py`, `live_vision.py`. Updated: `test_router.py`, `test_llm_modes.py` |
| Other | `code/demo/` (live gates, vision, samples); `README.md`; `.env.example`; `package_submission.py` (keeps demo CSVs); `analysis/README.md`; `.gitignore` (`/output.previous.csv`) |

## 9. Test and evaluation results

**Offline: 66 test runs pass.** They cover:
- cutoff filtering, snapshot trust, effective ad caps;
- optimizer gates, minimums, exclusions, shared caps; greedy against MILP on 60 random instances;
- constraint validation; tool-argument errors; the answer check;
- end-to-end runs with a scripted LLM:
  - exclusion executed;
  - constraints stated while finishing;
  - mismatch corrected;
  - persistent mismatch bounded and reported;
  - unsupported exclusion rejected;
  - conflicting constraints leave the budget unallocated;
  - malformed tool arguments get feedback;
  - provider failure raises;
  - pending results are never funded;
- changes to the request CSV and to the SQLite data drive the output;
- media frames and labels; a missing media file;
- router limits, cooldown, bounded retries, key change; LLM modes; single model call per identical input.

**Live (no stored responses, clean copies), all in `code/demo/`:**
- **Vision test:** 3 VLM calls on one image, one video window and one whole video (`live_vision.json`).
- **Gate on modified and rephrased requests** (`gate_20261213/`): every request that needed a plan change was executed in the booked plan, against 0 of 2 before the fix:
  - Northeast exclusion in 2 wordings;
  - 100-order minimum in 3 wordings ("100", "a hundred", "no fewer than 100");
  - case_236 evidence exclusion.
- **Gate evaluations:** 4/2/0, 2/0/0 and 1/0/0 (PASS/WARN/FAIL).
- **37 samples:** listed in section 1.
- **Remaining sample miss, case_25:** an LLM reasoning error. The model excluded an option on a reviewer's remark that the question overrides ("Apply the operator in the request"). Python can verify that a quote exists in the question, not that the reasoning about it is right.

**Final 500 run:** 383 PASS, 115 WARN, 2 FAIL. Top WARN reasons:

| Count | Reason |
|---|---|
| 59 | A completed comparison was not opened |
| 18 | The model did its own arithmetic (correct values) |
| 18 | A creative question without an inspection |
| 11 | A test question with no comparison |
| 9 | Peer ad not inspected |
| 8 | Decision rule without the primary metric |
| 6 | Test prices given but no cost estimate |

**Verdict by the model that answered the final analyst step** (the "model comparison"):

| Model | Cases | PASS % |
|---|---|---|
| Gemini 3.5 Flash-Lite | 248 | 76% |
| Gemini 3.1 Flash-Lite | 159 | 79% |
| NVIDIA Nemotron Ultra | 42 | 69% (more arithmetic warnings) |
| Gemma 4 31B | 22 | 91% |
| Cloudflare gpt-oss-120b | 14 | 50% |
| Others | 15 | 87% |

Small groups: treat as indicative only.

A live reasoning check, comparing cost per order between two options, was answered correctly by gpt-oss-120b and Mistral Small 3.1 and wrongly by Llama 3.3 70B and Llama 4 Scout, which are therefore not routed.

**LLM decisions in the final run:**

| Constraint | Count |
|---|---|
| Minimum outcomes | 35 |
| Shared caps | 26 |
| Unit values | 12 |
| Client-instruction exclusions | 22 |
| Evidence exclusions | 99 (many re-state an option that is already blocked) |

These changed 27 plans. 15 allocations differ from the previous submission.
- **Corrections:** 89 correction calls; 8 cases still unresolved, 1 of them at FAIL level.
- **Tool-argument errors:** 6.
- **LLM labels:** report definitions 27 authoritative, 52 standard, 54 unreliable; A/B notes 129 clean, 38 contaminated, 24 unclear.

## 10. Performance, reliability and scalability

| Metric | Value |
|---|---|
| Elapsed time | 03:17–04:32 UTC on 2026-12-13 (75 min), including my three restarts for fixes and providers; the final consistency run took 3 min 6 s (63 new calls, 1,063 reused) |
| Calls behind `output.csv` | 1,041 calls; 3,147,821 input + 583,900 output = 3,731,721 tokens; 7,463 tokens and 2.08 calls per request (`usage_report.md`) |
| Calls made across all segments of this run | 1,153 live calls, 4,264,531 tokens (includes answers superseded by the restarts) |
| Latency (main segment, 940 calls) | median 2.0 s, P95 46.3 s, max 114 s. Gemini Flash-Lite median 1.6–2.2 s; NVIDIA Ultra 32.9 s; Gemma 28.4 s |
| Retries and failures | 17 schema-invalid replies retried on another model; 18% of calls needed a fallback; provider errors seen: NVIDIA MiniMax "DEGRADED" (400), Gemma 503s, NVIDIA 429s, Mistral 402. No failed case |
| Replay | 0 calls; 10.5 s; 122 MB peak working set |
| Cost | $0.00 (free tiers; Cloudflare assumed on the Workers Free plan) |
| Scalability | Bound by free daily quotas and per-minute limits, not CPU or memory. One full live run uses most of a day's free quota across providers |

## 11. Estimated technical score

My rubric. Weights are mine; the categories follow the official "Scoring considers…" text and the requirements page.

| Area | Basis | Weight | Score | Justification |
|---|---|---|---|---|
| Output contract and completeness | Official | 10 | 10 | All format checks pass; exact replay |
| Decisions: eligibility, budget, objective, limit | Official | 20 | 18 | 0 rule violations in the independent recomputation; 36/37 sample allocations. LLM interpretation can be wrong (case_25) |
| Evidence, metrics, citations at the cutoff | Official | 15 | 13 | 270/270 sample metric rows; 725/752 worked citations; LLM trust labels add a new risk |
| Comparisons and test proposals | Official | 15 | 9 | 59 cases did not open a relevant comparison; 7/7 tests on the samples |
| Creative recommendations | Official | 10 | 7 | Real vision evidence; 18 creative questions without an inspection |
| Rationale consistency | Official | 5 | 4 | 2 FAIL (1 real); 8 unresolved answer problems |
| Evaluation workflow | Official (required) | 10 | 7 | Independent, per case, checks the LLM's constraints; heuristic intent checks; 1 known false positive |
| Usage report | Official | 5 | 5 | Complete, including failed attempts |
| LLM/VLM use beyond regex (requirements page) | Official (page) | 5 | 4 | Interpretation moved to the LLM; regex left for validation only |
| Engineering: tests, reproducibility, reliability | Mine | 5 | 4 | 66 test runs; bounded loops; exact replay; quality depends on which free model has quota |
| **Total** | | **100** | **81** | Not a prediction of HackerRank's score |

## 12. Limitations and submission conditions

**Limitations** (none is a mandatory-requirement failure):
1. **Quota-driven quality:** answer quality depends on which free model has quota. Weaker models gave shallow investigations (59 comparisons left unopened).
2. **Verifying support, not reasoning:** LLM exclusions are verified to have support, but not to be reasoned correctly (case_25). Evidence exclusions often restate blocked options, which is harmless but noisy.
3. **LLM data labels:** mislabelled report trust or A/B contamination changes the evidence. The labels are saved per run (`text_labels.json`), and the evaluator's rule-based reading flags disagreements.
4. **Not deterministic:** a live run is not deterministic. Replay is exact; a fresh live run will differ in wording, tools, tests and sometimes allocations.
5. **Evaluator heuristics:** its intent checks are keyword-based, and one false positive remains (case_138).
6. **External terms:** NVIDIA's trial terms (evaluation use) and Cloudflare's plan assumption.

**Conditions for `code.zip`** (you are packaging; I made no zip):
1. Include `code/traces/20261213T052916/`. It holds the full trace of every case in the run that wrote `output.csv`.
2. Include `code/llm_cache/` so replay works, plus both regenerated reports in `code/evaluation/`.
3. `package_submission.py --trace-dir code/traces/20261213T052916` does this.
4. Decide whether to include `code/analysis/` (design-time scripts; see its README).
5. Do not upload `output.previous.csv`, `code.zip` or `code.previous.zip` from earlier runs.
6. Nothing is committed yet. `log.txt` and the agent trace export are yours to package.

`submission_audit.md` (earlier today) is superseded by this report.
