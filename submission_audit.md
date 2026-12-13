# Submission-readiness audit

> Superseded by `technical_report.md` (2026-12-13, after the agent rework and the final 500 run).: "Are the Campaigns Working?"

Audit date: 2026-12-13. Scope: the working tree at the repository root, the submitted run `code/traces/20261212T215040`, and `output.csv`. No code was changed for this audit.

**How the figures were obtained.** Every figure below comes from:
- a command run during this audit;
- the run's own trace files; or
- the source code, cited by file and line.

Anything that could not be measured is marked **UNVERIFIED**. The weighted score in Section 3 is my own proposal. HackerRank has not published its scoring method, so no figure here predicts the official score.

## 0. Update after the live-mode work (later on 2026-12-13)

This update supersedes the sections below where they disagree.

**Changes made:**

| Change | Detail |
|---|---|
| Live is the default | `--llm-mode live` calls the APIs for every request. `resume` and a strict `replay` are opt-in; a replay miss raises `StoredResponseMissing`. The `offline`/template path was removed, along with the dead interpreter and composer code (`language.py`, `spec.py`, `pipeline.py`, `report.py`, config routes) |
| M3 fixed | Router retries are bounded: `ProviderUnavailable` after max(6, 3 × candidates) errors or 15 minutes for one call |
| M4 fixed | Failed schema-invalid attempts are now counted. The regenerated `usage_report.md` for the submitted run shows 1,357 calls and 4,815,176 tokens (was 1,336 and 4,675,639) |
| C1, C2 fixed | README corrected; `tzdata` added to `requirements.txt` |
| Tests | 25 unit tests, all passing, now covering bounded retries and the three modes |
| Reproduction | After all of these changes, strict replay still reproduces `output.csv` byte for byte (0 API calls, clean copy, no `.env`) |
| Packaging | `package_submission.py` now keeps `code/demo/*.csv` |

**Live check on 5 modified requests** (clean copy, no stored responses; full detail in `code/demo/live_demo_results.md`):
- **Completion:** 5 of 5 completed with 18 live calls and 85,689 tokens.
- **Where it worked:** the LLM chose its own tools per request and interpreted new constraints correctly. In 3 of 3 requests that needed only investigation, it met the expectations written beforehand.
- **Where it failed:** in **2 of 2 requests that needed a revised plan, the revision was not applied**. The rationale says "do not fund X" while `allocations_json` funds X. One request's `allocate` call was rejected over a stray argument; in the other, the model never called `allocate` before the tool-free last round.
- **Same defect in the submitted run:** case_236. The LLM excluded ad_12 through `allocate` and described the new plan, but did not adopt it.
- **Evaluator:** it had passed these contradictions. A new check now fails them, so the submitted run's verdicts are **428 PASS, 71 WARN, 1 FAIL**.

**Revised verdict: CONDITIONALLY READY**, with one more condition. The decision-application weakness must either be:
- **accepted and documented**, as it now is in the README and `evaluation.md`; or
- **fixed.** A robust fix changes the analyst protocol: the final answer would carry the constraints the model endorses, and Python would always re-run the allocator with them. That changes the prompt and schema, so every stored response becomes invalid, and keeping `output.csv` consistent with the code would need a full live rerun of all 500 requests (about 2 hours, most of a day's free quota).

**Revised score: 80/100.** B drops from 19 to 18 (one confirmed contradiction in the submitted output). G drops from 7 to 6, because the evaluator missed it until this check was added. J rises from 3 to 4 (M3, M4, C1 and C2 fixed; dead code removed; tests added).

## 1. Executive summary

| | Result |
|---|---|
| Completion | 500/500 requests answered by the LLM analyst loop, 0 failed cases, 0 rows with validation problems |
| Correspondence | Replaying the stored responses in a clean copy with no API keys and no network calls reproduces `output.csv` **byte for byte**, in 37–105 s |
| Fresh execution | A clean copy (committed plus non-ignored files, no stored responses) with real keys completed 3 test cases live: 18 calls, no errors |
| Output contract | Header exact, 500 unique IDs matching the request file, every JSON cell an array of objects in compact form, UTF-8, LF only, budget reconciles in 500/500, pending or unavailable values are `null` |
| Internal evaluator | 429 PASS, 71 WARN, 0 FAIL. Self-written, so not independent; it contains known false positives (see 4.4) |
| Proposed score | **81 / 100** (my rubric, Section 3) |
| Verdict | **CONDITIONALLY READY**: no blocker in the agent or `output.csv`. The documentation and packaging issues in Section 7 must be fixed before `code.zip` is built. None of them requires rerunning the agent. |

## 2. Reproducibility

### 2.1 Will a rerun give the same results?

- **Replay (default mode, stored responses present): identical.**
  - Verified with `main.py --workers 5` in a clean copy holding `code/llm_cache/` and no `.env`.
  - Result: 0 API calls, 1,409 stored responses replayed, output byte-identical to `output.csv`.
  - The router is built lazily and was never built (no `llm_usage/` was created), so this mode needs no key and no network.
  - It only works if `code/llm_cache/` is shipped. That folder is git-ignored; `code/package_submission.py` does include it.
- **Fresh run (no stored responses, or `--llm-mode refresh`): varies.**
  - Measured on case_36 (simple), case_71 (A/B test, video and creative) and case_83 (pending result), each run twice fresh and compared with the submitted rows:

| Field | Same across submitted, run 1 and run 2? |
|---|---|
| `allocations_json`, `unallocated_budget_usd`, `decision_metrics_json` | identical in 3/3 cases |
| `evidence_refs_json`, `comparisons_json`, `creative_recommendations_json` | identical in 2/3. In case_71 the proposed test changed every run: "revised hook copy" vs "running-specific copy line" vs "lifestyle vs product-on-ear visual framing" |
| `rationale` | different in every run |

  - Allocations can change on a fresh run, but only in a bounded way. The analyst can adopt a re-run of the certified allocator with constraints taken from the question (`analyst.py:343`, `use_plan="last_allocate"`); this happened in 5/500 submitted cases. Every allocation still comes from the allocator, and `validate()` checks budget and caps.
  - Evaluator verdicts would also shift: tool choice differs between runs, and some WARN checks depend on which tools were called.

### 2.2 Sources of nondeterminism

| Factor | Effect in this code |
|---|---|
| Model selection and provider switching | The router (`router.py:197-238`) picks the first model in the route order that has quota at that moment. The submitted run used 11 models; 334/500 cases were answered by more than one model, and 150/1,077 fresh calls (14%) needed a fallback. Which model answers depends on the time of day and on the quota state in `code/llm_usage/quota_state.json`. |
| Temperature and seed | `temperature=0` and `seed=20261212` are sent (`providers.py:121,125`, `providers.py:177`). Hosted providers do not guarantee deterministic output even then; some models reject `seed`, which is then dropped (`providers.py:130-136`). |
| Caching | The cache key is the prompt version, task, system prompt, input parts and schema (`llm.py:135-139`). Provider and model are deliberately left out. Each agent round's input includes the earlier tool results, so one changed reply changes every later key in that case. Any change to prompts, fact-sheet code or tool output formats misses the cache and forces live calls. |
| LLM nondeterminism | Affects tool choice, the decision to re-allocate, wording, proposed test designs and creative recommendations. Numbers in the JSON columns come from code, but numbers written in the `rationale` come from the model (42 cases recomputed values themselves; all were checked as correct). |

### 2.3 Clone, configure keys, run without stored responses

- **Verified on 3 cases.** `.tmp/audit_clean`, a copy of only the committed and non-ignored files, ran with keys loaded from `.env` (values never printed) and completed live.
- **A full 500-request run from scratch is UNVERIFIED in this audit** and was deliberately not repeated. Its cost is known from the submitted run: about 1,100–1,400 calls, about 2 hours with 5 workers, and most of a day's free quota across NVIDIA, Gemini and OpenRouter.
- **Risks for a third party:**
  1. **Missing timezone package (verified).** `tzdata` is missing from `code/requirements.txt`. With it absent, `ZoneInfo("America/Los_Angeles")` raises `ZoneInfoNotFoundError`. That zone is Gemini's quota reset time (`providers.json:78`), used in `router.py:113`. This breaks Windows and slim Linux images on the first live call; it is installed in this `.venv` only by hand.
  2. **Free-tier model IDs and limits change.** Aliases are resolved by regex against the live model lists (`router.py:75-109`), which softens this, and the route order in `config/providers.json` reflects quotas observed on 2026-12-12.
  3. **NVIDIA terms.** NVIDIA's API trial terms allow evaluation use, not production.
  4. **The repository has no commits of the solution.** Every file under `code/` except the four starter files is untracked, so a `git clone` of the remote today gets only the starter. This does not matter if the solution is delivered through `code.zip`, which is how the challenge collects it.

## 3. HackerRank requirement compliance

### 3.1 Requirements taken from the challenge documents

| # | Requirement (source) | Verdict | Evidence |
|---|---|---|---|
| R1 | An agent with tools to retrieve the brief, query performance and inspect creatives (problem statement, "What You Need to Build") | PASS | 12 tools in `analyst.py:105-318`. Usage across 500 cases: `get_report_history` 253, `get_ad_limits` 222, `get_brief` 216, `get_ab_test` 180, `get_ad` 161, `inspect_creative` 87 |
| R2 | Use completed comparisons when relevant, propose tests when more evidence would change the decision, and give arms, what varies, what is held fixed and a decision rule (problem statement, "When to use an A/B comparison") | PARTIAL | 96 analysed and 120 proposed comparisons in 174 rows; arm results are recomputed (`pipeline.py:237-245`). Weaker spots: 16 cases where a completed comparison was not opened by the model, and 12 where the question mentions a test but `comparisons_json` is empty (some are evaluator false positives, e.g. case_83) |
| R3 | Test cost (both arms plus fees) compared with the budget left after rollout, and timing, when the request gives them (problem statement) | PASS | Implemented in `pipeline.py:58-72` and `analyst.py:303-318`. The timing rule assumes a 3-day reporting lag, which is a hard-coded assumption |
| R4 | Leave unsupported spending unallocated and explain what would change the plan (problem statement) | PASS | 52 rows fully unallocated, with reasons in the rationale. Whether every rationale states what would change the plan was **UNVERIFIED** at scale |
| R5 | Creative claims cite a timestamp, image detail or copy line; new creatives come with a brief (problem statement, "How to use creatives and peer ads") | PARTIAL | 145 rows have creative recommendations, with references checked by `fix_source` and `validate`. 5 creative questions had no inspection; vision was used on about 30 distinct images or video windows |
| R6 | Peer ads used as a benchmark only when comparable (problem statement) | PASS | `get_peer_evidence` returns region, audience and dates (`analyst.py:235-250`), used in 55 cases; 1 warning where the peer ad was not inspected |
| R7 | Evaluator: write and run evals over the whole agent, covering evidence, reasoning and decision, with one verdict per scored `case_id` (problem statement, `evaluation.md`) | PASS | `code/evaluation/main.py` (500 lines, imports nothing from `agent/`) recomputes from SQLite; `evaluation.md` has 500 verdict rows with reasons and steps |
| R8 | Develop the checks from the samples and worked plans (problem statement) | PASS | Sample-agreement section; sample run v3 matched 37/37 allocations, 270/270 metric rows and 737/752 citations |
| R9 | `output.csv`: exact header, 500 rows, JSON arrays of objects, compact single-line JSON, UTF-8, LF, `null` for pending and `0` for confirmed zero (README "Output", SUBMISSION "Output CSV") | PASS | Independent check in this audit: header exact, 500/500 IDs, 0 duplicates, 0 bad or non-compact cells, 0 CRLF, no BOM, 0 pending or unavailable values that are non-null |
| R10 | `output.csv` produced by running the solution, not hand-edited (SUBMISSION) | PASS | Byte-identical replay (2.1) |
| R11 | `usage_report.md`: providers and models, calls, input and output tokens, totals, average per request, estimated cost overall and per request, per-model breakdown, from the run that produced `output.csv` (problem statement) | PASS (minor issue) | All fields present, $0.00. The 21 failed attempts in this run (139,537 tokens, about 3%) are left out of the totals (`llm.py:184`), and the "Purpose" cell for the `agent` task is blank |
| R12 | No keys or credentials in submission files (problem statement, SUBMISSION) | PASS | Pattern scan of `code/`, `log.txt` and `output.csv` for NVIDIA, Google and OpenRouter key formats found 0 matches; `.env` is git-ignored; `.env.example` holds placeholders only |
| R13 | `code.zip`: runnable agent, evaluator, tools, prompts, config templates, dependency manifest, README with setup and one reproduce command, explaining how comparisons are used, how the evaluator reviews decisions, and nondeterminism and costs; plus the scored traces and both reports (SUBMISSION "Code ZIP", README "Submission") | PARTIAL | All the content exists, but the README contains false statements and `requirements.txt` lacks `tzdata` (Section 7, items C1 and C2). Traces and the cache are git-ignored, so they reach the zip only through the packaging step |
| R14 | Append-only `log.txt` in the per-turn format (AGENTS.md) | PASS (format not re-audited) | 1 session-start entry and 28 dated entries |
| R15 | `chat_transcript.zip` with `log.txt` and `agent-trace.zip` (SUBMISSION) | NOT ASSESSED | Packaging is the owner's task, outside the scope of this audit |
| R16 | Use `as_of` as the cutoff, eligible scopes, primary metric, secondary limit and remaining budget (AGENTS.md checks) | PASS (self-verified) | Enforced in `evidence.py` and checked independently by the evaluator: 0 FAIL. Only a check by someone else could confirm it independently |

**Mandatory criteria:** `output.csv`, `evaluation.md` and `usage_report.md` meet the published contract. `code.zip` will meet it once items C1–C3 in Section 7 are fixed during packaging.

### 3.2 Weighted score (my proposed rubric)

- **Official basis:** the README "Evaluation" paragraph lists eligibility, budget reconciliation, the objective and secondary limit, and whether metrics, creative recommendations, comparisons, citations and rationale follow from the evidence by `as_of`. The deliverables are those listed in SUBMISSION.md.
- **My own:** the weights, and rows I and J.

| Area | Basis | Weight | Score | Justification |
|---|---|---|---|---|
| A. Output contract and completeness | Official | 10 | 10 | Every format check passes, verified independently (R9) |
| B. Decision validity (eligibility, budget, objective, secondary limit) | Official | 20 | 19 | 0 FAIL from an independent recomputation; exact MILP equals greedy in 500/500; 37/37 sample allocations match the worked plans. One point off because the evaluator that confirms this is my own |
| C. Evidence and metrics at the cutoff, citations | Official | 15 | 13 | Metrics come from code; 98% of citations matched the worked samples (737/752) |
| D. Comparison findings and test proposals | Official | 15 | 10 | 28 investigation-coverage warnings out of 500, and proposed test designs are unstable across runs (2.1) |
| E. Creative recommendations | Official | 10 | 7 | 5 creative questions with no inspection; little vision evidence; references validated |
| F. Rationale | Official | 5 | 4 | Readable (median 77 words); 42 cases did their own arithmetic (correct, but against the design) |
| G. Evaluator deliverable | Official deliverable | 10 | 7 | Independent recomputation, per-case verdicts with steps. Ask detection is regex-based and has false positives; the derived-number check is lenient; same author as the agent |
| H. Usage report | Official deliverable | 5 | 4 | Complete, but about 3% of tokens (failed attempts) are not counted |
| I. Agent design and autonomy | Mine | 5 | 4 | Section 4 |
| J. Engineering, reproducibility, tests | Mine | 5 | 3 | Section 5 |
| **Total** | | **100** | **81** | |

## 4. AI agent architecture

### 4.1 Is it a genuine agent?

Yes, but a bounded hybrid, and it is better described that way than as fully autonomous.

| | Deterministic code | LLM (`analyst.py:321-368`) |
|---|---|---|
| Responsibility | Evidence filtering at the cutoff, eligibility gates, the budget plan (greedy fill checked against an exact MILP), all JSON metrics, A/B arm results, validation | Reads the question and a fact sheet, chooses tools for up to 3 rounds (at most 5 calls per round), interprets the results, decides whether to re-allocate with constraints from the question, and writes every finding, proposed test, creative recommendation and rationale |
| Evidence that it is real | n/a | Behaviour varied by case: 66 cases used 1 round, 121 used 2, 301 used 3, and 12 needed the finish-only call. 46 cases called `allocate`, of which 5 adopted the new plan. Tool mix differed with the question (`inspect_creative` 87, `get_video_segments` 43, `get_peer_evidence` 55) |

**Limits on autonomy:**
- The allocation is decided before the LLM runs. In 495/500 cases the final allocation is the deterministic baseline, so the budget decision is mostly algorithmic and the LLM's influence is on investigation and explanation.
- `tool_hints()` (`pipeline.py:28-41`) tells the model where extra evidence exists, which narrows the search for it.
- Arguments the model passes to `allocate` must appear in the question text (`analyst.py:101`); the check is a substring match (see 5.1).

### 4.2 Is the split between deterministic code and LLM reasoning appropriate?

Yes, for this task. Budget reconciliation and cap compliance are guaranteed: 0 violations in 500 cases, checked by `validate()` and by the evaluator.

The trade-offs:
1. The LLM cannot override an allocation that is wrong for a reason the rules did not encode.
2. Constraint detection and snapshot authority rely on phrase lists tied to the dataset's wording (`evidence.py:20-25`, `spec.py:38-80`). They work on this synthetic dataset but would be brittle on rephrased questions.

### 4.3 Fallback and failure handling

**What works:**
- Quota-aware routing: per-minute and per-day request and token limits with a 0.9 margin, persisted across runs.
- A cooldown after a 429.
- Fallback on server, quota, auth and empty-output errors.
- A schema-invalid reply is retried on a different model (`llm.py:160-180`).
- No silent substitution: an unfinished case raises `AgentIncomplete` (`pipeline.py:226-228`), and an incomplete run writes only `*.partial.csv` (`main.py:107`).
- A rerun resumes from stored replies. This was exercised for real: the first attempt left 397 cases undone, and the resumed run completed them.

**Gap:** see 5.1, item M3.

### 4.4 Evaluator independence and its limits

`evaluation/main.py` reimplements snapshot selection, ad-cap timing and pooling from raw SQLite (no `agent` import).

Weaknesses:
- The "asks" checks are regex-based and can flag correct answers. Example: case_83, where the client's note made a test conditional on a result that hadn't happened, so omitting the test was right.
- `split_derived()` accepts any sum, difference, ratio or percentage of pool numbers within tolerance, so it is lenient.
- The same author wrote the evaluator and the agent, so shared misunderstandings would not be caught.

## 5. Code quality and engineering

### 5.1 Findings

**Strengths**
- Clear module boundaries:
  - `data.py` (loading)
  - `evidence.py` (cutoff and authority)
  - `spec.py` (question rules)
  - `allocator.py` (greedy plus MILP)
  - `report.py` (JSON columns)
  - `analyst.py` (tools and loop)
  - `llm.py` (cache, validation, usage)
  - `router.py` and `providers.py` (routing and adapters)
- About 2,450 lines in the agent and evaluator, readable naming, Pydantic schemas for every LLM output, a trace for every step.
- No case, ad, scope or brand IDs hard-coded in `agent/` (grep confirmed).
- Keys are read from the environment only; requests send a generic User-Agent.

**Major issues** (none blocks submission)

| ID | Location | Issue |
|---|---|---|
| M1 | `code/README.md` | Factually wrong statements, listed in Section 7 item C1 |
| M2 | `code/requirements.txt` | `tzdata` missing; failure reproduced (2.3) |
| M3 | `router.py:197-231` | No overall cap on attempts. If every candidate keeps failing with `bad_request`, `server` or `empty_output`, the loop resets `tried` and retries forever with 1 s sleeps, and there is no per-case timeout. It did not occur in the submitted run, but a persistent provider fault would hang the run rather than fail it |
| M4 | `llm.py:184`, `evaluation/usage_report.py` | Tokens of failed schema-invalid attempts are not counted (139,537 tokens in the submitted run); tokens spent by earlier aborted attempts are not attributed either |
| M5 | `code/tests/` | Unit tests cover only the router (15 tests, pass). There are none for `evidence` (cutoff, authority, pooling), `allocator`, `spec`, `report`, `pipeline.validate` or the evaluator; core correctness rests on the self-written evaluator and sample agreement |

**Minor issues**
- **Dead code:**
  - `language.py`: `interpret()`, `compose()`, `INTERPRETER_SYSTEM`, `COMPOSER_SYSTEM`, `CONSTRAINT_TRIGGER`
  - `spec.numbers_in_question` (used only by the dead `interpret`)
  - `providers.json`: the `interpret`, `compose` and `judge` routes
  - `llm.json`: the `compose` version
  - `pipeline.MAX_ROUNDS` (a duplicate)
  - `spec.asks`, always empty yet sent to the model
  - `facts["creative_observations"]`, always empty
  - the `spec.py` docstring still mentions "the Gemini interpreter"
- **Stale cache:** `code/llm_cache/compose` (580 files) and `interpret` (143) are unused but would be shipped by `package_submission.py`.
- **Duplicated logic:** test feasibility (`pipeline.py:58-72` and `analyst.py:303-318`); stress-test arithmetic (`pipeline.py:161-169` and `analyst.py:293-301`).
- **Robustness and style:**
  - `_in_question` (`analyst.py:101`) uses a substring match ("5" matches "15" or "2025").
  - `Toolbox.feasibility` is set outside `__init__`.
  - Tool results are silently cut to 1,800 characters (`analyst.py:351`).
  - `datetime.utcnow()` is deprecated (`router.py:83,256`).
  - Many imports sit inside functions.
  - The 3-day reporting lag is hard-coded (`pipeline.py:69`, `analyst.py:315`).
- **Dependency pinning:** `pydantic>=2` is unpinned and there is no lockfile.
- **Untracked, non-ignored files:** `code/tests/live_providers_report*.json`, and the exploratory `code/analysis/*` (fine to keep, but they are not part of the runtime).
- **Stale files** (ignored, not in version control): root `output.partial.csv`, `code.zip`, `code.previous.zip`; `code/*.csv` and `code/*.log` from development runs.
- **Logging:** call traces have per-call latency but no timestamps, so per-case and total wall time can only be rebuilt from file times.

### 5.2 Security and credentials

- `.env` is git-ignored (`git check-ignore` confirmed).
- No keys were found in code, traces, the cache, `log.txt` or `output.csv`.
- Provider error bodies are truncated and stored in `quota_state.json` (git-ignored, no secrets observed).

### 5.3 `.gitignore`

It correctly ignores:
- `.env*` (except the example), `.venv/`, `__pycache__/`, `.tmp/`, `.temp/`
- the cache, traces and usage state
- `code/*.csv`, `code/*.log`
- root `log.txt`, `output.csv`, `*.partial.csv`
- the submission zips, `agent-trace/`, `submission-stage/`, editor files

Note that it also ignores `code/llm_cache/` and `code/traces/`, which the challenge expects inside `code.zip`. Packaging must add them explicitly, which `package_submission.py` does.

## 6. Performance and reliability (measured)

| Metric | Value | Source |
|---|---|---|
| Wall time, submitted run | 2 h 01 m 50 s (21:50:40 to 23:52:30 +01:00), 5 workers | trace directory name and `run_summary.json` modification time |
| Elapsed time including the aborted attempts | 2 h 26 m 49 s from the first 500-case start (21:25:41) | trace directories |
| Average wall time per request | 14.6 s (7,310 s / 500); about 18.4 s per newly processed case | derived |
| Throughput | about 3.3 new cases per minute with 5 workers, limited by provider rate limits | derived |
| Call latency, fresh calls (n=1,077) | mean 21.8 s, median 17.7 s, P95 56.5 s, max 146.0 s | `llm_calls.jsonl` |
| Latency by model (median / P95) | MiniMax 3.5 / 9.7 s; Ultra 26.6 / 63.7 s; Gemma 4 31B 30.7 / 57.0 s; OpenRouter Ultra 30.5 / 85.9 s | same |
| LLM time per case (sum of call latencies) | median 51.6 s, P95 118.2 s, max 208.3 s | same |
| Calls per request | 2.67 (usage report); trace median 3, P95 5, max 7 | usage report and trace |
| Tokens per request | 9,351 average (usage report); trace median 9,607, P95 17,781, max 28,870 | same |
| Total tokens, submitted run | 3,643,612 input + 1,032,027 output = 4,675,639, plus 139,537 in failed attempts not counted | usage report and trace |
| Total tokens, all development and test runs on 2026-12-12 | 7,333,176 over 2,327 fresh calls (all traces), plus 77,328 over 18 calls in this audit | traces |
| Cost | $0.00 (free tiers only) | usage report |
| Rate limits and provider reliability | last 200 router errors (22:06–22:51): Gemma 4 31B 503 ×104, Ultra 429 ×74, MiniMax 429 ×12, Ultra empty output ×4, Gemma 429 ×4, network ×2; 21 schema-invalid replies; 14% of calls needed fallback | `quota_state.json` and trace |
| Cache efficiency | 1,409 replayed lookups; 99 stored creative observations reused across cases; replay of 500 cases takes 37–105 s with 0 calls | replay test |
| Recovery from interruption | Verified: the aborted attempt (397 skipped) resumed to 500/500 | traces 20261212T213839 and 20261212T215040 |
| Peak memory | 113 MB working set during the full 500-case replay; **live-run memory UNVERIFIED** (not instrumented) | measured in this audit |

**Scalability and bottlenecks:**
1. Provider rate limits dominate: NVIDIA Ultra allows about 10–11 calls per minute, and Gemma 4 31B is slow and often returns 503.
2. Free daily quotas cap a full fresh run at roughly one per day.
3. The router writes `quota_state.json` after every call, which is minor I/O.
4. CPU and memory are not limiting: replay takes about 0.07–0.2 s per case.

## 7. Submission readiness

**Blockers (must fix before building `code.zip`; none needs an agent rerun):**

- **C1. `code/README.md` says things that are no longer true.**
  - "The submitted run used only Gemini Flash-Lite": in fact 11 models were used, led by NVIDIA Nemotron Ultra, MiniMax M3.1 Flash and Gemma 4 31B.
  - "`--llm-mode refresh` will produce different wording (never different numbers)": false. Allocations can change through `last_allocate` (5/500), and proposed tests and creative recommendations change (2.1).
  - "reproduces the submitted file exactly without any API key": true only when `code/llm_cache/` is shipped. That needs saying, because the folder is git-ignored.
  - "Language models … read question text": the analyst reads the question; the separate interpreter is dead code.
- **C2.** Add `tzdata` to `code/requirements.txt`.
- **C3.** `code.zip` must contain `code/llm_cache/` and the scored trace `code/traces/20261212T215040/`, together with both reports. `package_submission.py --trace-dir code/traces/20261212T215040` does this. Do not upload the existing `code.zip` or `code.previous.zip`: they come from the older pipeline.

**Should fix (quality):**
- M3 (bound the retry loop)
- M4 (count the tokens of failed attempts, or state that they are excluded)
- remove dead code and the stale `compose`/`interpret` cache folders
- delete the root `output.partial.csv`

**Caution:** editing prompts, the fact-sheet code (`pipeline.py`, `report.py`, `evidence.py`) or the tool output formats changes the cache keys. `output.csv` would then no longer replay, and a live rerun would be needed. The README and requirements fixes above do not touch the cache keys.

**Is `output.csv` current?** Yes. It was regenerated byte-for-byte from the current code and the stored responses (2.1).

**Can an evaluator run it?**
- With the shipped cache: yes, offline. This was verified in a clean copy with no `.env`.
- Without the cache: yes, given at least one key (NVIDIA, Gemini or OpenRouter), `tzdata` on Windows, and enough free daily quota. This was verified on 3 cases; a full run takes about 2 hours.

## 8. Final verdict

**CONDITIONALLY READY.**

The agent is genuinely functional, and its decisions are internally consistent:
- it ran end-to-end on all 500 requests with real LLM calls;
- it is a real tool-using, bounded agent with a deterministic, certified decision core;
- `output.csv` meets the contract and reproduces exactly.

The conditions are documentation and packaging corrections (C1–C3), not engineering rework.

Remaining risks after those are fixed:
1. The weaker investigation coverage on comparison and creative questions, about 6% of cases.
2. Proposed test designs vary on a fresh rerun.
3. Correctness is confirmed only by a self-written evaluator.
4. Thin unit-test coverage outside the router.
