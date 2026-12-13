# Campaign budget allocation agent

Recommends which ads to fund, where, and how much for each marketing request, with metrics,
creative recommendations, A/B findings or proposed tests, cited evidence and a rationale.

An LLM analyst (free-tier cloud APIs only) investigates each request with tools, reads the client's
constraints from the question, decides, and writes the answer. A vision model looks at ad images and
time-labelled video frames on request. Python does what must be exact: it filters evidence to the
cutoff, computes every metric, runs the budget optimizer, verifies each constraint the LLM states,
executes it, and checks that the written answer matches the plan that was booked.

## Setup

Python 3.11 (3.10+ should work). From the repository root:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r code/requirements.txt      # Windows; use .venv/bin/python elsewhere
cp code/.env.example .env                                         # add the free-tier keys you have
```

Keys (all optional; the router skips providers without one): `GEMINI_API_KEY`,
`NVIDIA_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`. Check them with:

```bash
.venv/Scripts/python code/main.py --probe
```

## Run the agent

```bash
.venv/Scripts/python code/main.py                     # live (default): calls the models for every request
```

This reads `dataset/marketing_requests.csv`, calls the LLM APIs, and writes `output.csv` at the
repository root plus traces in `code/traces/<run_id>/`. All 500 requests take about 2 hours and
1,100-1,400 calls, which is most of a day's free quota across NVIDIA, Gemini and OpenRouter.

LLM modes (`--llm-mode`):

| Mode | What it does |
|---|---|
| `live` (default) | Every model call goes to a live API. Responses are also stored in `code/llm_cache/` for later replay, never read back in this mode. |
| `resume` | Reuses stored responses where they exist and calls the APIs for the rest. Use it to finish a run that stopped on free-tier quotas. |
| `replay` | Stored responses only; no keys or network needed. A missing response fails that case with `StoredResponseMissing`. |

Failures are explicit; no answer is ever substituted for a model's:
- **No usable key:** `RuntimeError`.
- **Quotas used up:** `AllQuotasExhausted`; no new cases are started.
- **A provider keeps failing:** `ProviderUnavailable` after max(6, 3 × candidate models) errors, or 15 minutes for one call.
- **Schema-invalid reply twice:** `RuntimeError`.

Failed cases are listed in `run_summary.json`. The run exits with code 1 and writes only `<out>.partial.csv`, never `output.csv`.

### Reproduce the submitted output.csv exactly

```bash
.venv/Scripts/python code/main.py --llm-mode replay
```

This needs the stored responses of the submitted run in `code/llm_cache/` (shipped in `code.zip`;
git-ignored). It makes 0 API calls and reproduces `output.csv` byte for byte. This was verified on
2026-12-13 in a clean copy without `.env`.

Other options: `--samples` (37 sample requests), `--requests <csv>`, `--cases case_01 case_02`,
`--workers N`, `--probe`, `--quota-status`.

## Evaluate

```bash
.venv/Scripts/python code/evaluation/main.py --output output.csv --trace-dir code/traces/<run_id>
.venv/Scripts/python code/evaluation/usage_report.py --trace-dir code/traces/<run_id>
```

Writes `code/evaluation/evaluation.md` (one verdict per scored case) and
`code/evaluation/usage_report.md`. On the samples, add
`--requests dataset/sample_marketing_requests.csv --worked dataset/sample_output.csv`.
`code/evaluation/trace_summary.py --trace-dir ... --out ...` writes a readable account of each case:
the LLM's notes, the tools it chose, their results, the plan it adopted, and every model call with
its latency and tokens.

Unit tests (no network; router limits and fallback, bounded retries, and the live/resume/replay
modes): `.venv/Scripts/python -m unittest discover -s code/tests -v`. Live provider tests (real
calls): `.venv/Scripts/python code/tests/live_providers.py`.

## Live check on modified requests

`code/demo/` contains 5 requests the agent had never seen, with the expected behaviour written before
the run, and the results of a live run in a clean copy with no stored responses (`live_demo_results.md`).

## How the agent works

Custom agent loop in plain Python (no agent framework; see "Why no framework" below).

```
marketing_requests.csv + SQLite tables + briefs + media
        |
        v
[LLM] semantics.label_texts      reads every measurement definition and A/B assignment note the run can reach
        |                        (trust: authoritative / standard / unreliable; assignment: clean / contaminated / unclear)
        v
[Py ] evidence.build             evidence visible at as_of; most trusted snapshot; effective ad caps; no contaminated pooling
[Py ] allocator.allocate         plan with no client-specific constraint (gates + greedy, certified by an exact MILP)
[Py ] pipeline.facts_for         fact sheet: every option, why it is blocked, metrics, A/B arm results, tool hints
        |
        v
[LLM] analyst.investigate        up to 3 rounds; each round: state/revise plan_constraints, call up to 5 tools, or finish
        |   ^                    tools: brief, report history, ad limits, A/B test, video segments, inspect_creative [VLM],
        |   |                           ad copy, peer evidence, stress test, test feasibility, calculator
        |   +-- [Py] spec.validate_constraints -> allocator.allocate (booked plan shown back every round)
        v
[Py ] analyst.check_answer       funded_options == booked plan? cited IDs real? every finished test analyzed?
        |                        decision rules name the primary metric and the limit?
        +-- problems -> [LLM] correction (at most 2), then any remaining problem is recorded and reported
        v
[Py ] pipeline.run_case          assemble output row from computed numbers + the analyst's text; validate()
        v
output.csv + code/traces/<run_id>/ (cases.jsonl, llm_calls.jsonl, text_labels.json, run_summary.json)
```

### Who decides what

| Decision | Made by | Checked by |
|---|---|---|
| Which evidence counts at the cutoff (dates, effective caps) | Python | evaluator recomputation |
| How far a report's count can be trusted; whether an A/B delivery is contaminated | LLM (`semantics.py`) | evaluator's own rule reading (a different method) |
| What the question asks, which constraints the client states | LLM analyst | Python: verbatim quote, numbers in the quote, IDs in the case |
| Excluding an option because of evidence | LLM analyst | Python: the cited record must be visible and about that option |
| Which tools to call, which creative frames to look at | LLM analyst | bounded rounds and calls; argument schemas |
| Budget amounts | Python optimizer under the accepted constraints | MILP certificate, `validate()`, evaluator |
| Interpretation of A/B results, proposed tests, creative briefs, rationale | LLM analyst | `check_answer`, evaluator |

The LLM cannot fund an option that fails eligibility, confirmed outcomes, the secondary limit or a
cap: constraints can only narrow the plan or set the per-unit values the client states.

### Images and video

`inspect_creative(ad, start_s?, end_s?)` sends the media itself to a vision model (route `observe`:
Gemini Flash-Lite, Gemini Flash, Gemma 4 31B, NVIDIA Nemotron VL, OpenRouter free vision models; only
image-capable models are eligible). Images go as one JPEG (longest side 640 px). Videos go as frames
read with OpenCV, each preceded by its time label: 3 frames for a window the analyst chooses (usually
from `get_video_segments`), or up to 6 evenly spaced frames for the whole video. The model returns
on-screen text, a description and a per-frame timeline the analyst can cite. Audio is not analysed.
Peer ads of the campaign can be inspected the same way. A missing file is reported to the analyst as
an error. `code/tests/live_vision.py` runs the vision path on its own and saves what the model saw.

### Why no framework

The loop is about 150 lines (`analyst.investigate`): state is a small dict (accepted constraints,
booked plan, history), tools are methods with pydantic argument schemas, termination is a round
limit plus one finish call, and every step is written to the trace. Free-tier models are reached
through JSON-mode requests rather than native function calling, because several of the free models
do not support function calling reliably. LangGraph would add graph state, checkpointing and
visualisation, but the failures seen in this project (a decision not reaching the plan, provider
rate limits) are solved by the execution contract and the router, not by orchestration. It was not
added.

### How comparisons are used

A completed comparison is used only if it was reported by the cutoff. Each arm's spend, qualifying
outcomes and secondary counts are recomputed, leaving out deliveries whose assignment note the LLM
labelled contaminated (unless that is the arm's only delivery), and reported in `arm_results`. The
analyst must write an analyzed entry for every completed comparison (checked). A single element gets
credit only when the test changed only that element. Proposed tests must name the primary metric and
the secondary limit in their decision rule (checked); when the question gives prices,
`test_feasibility` compares the cost of both arms plus fees with the budget left after the booked plan,
and the timing with a reporting lag measured from the data.

### How the evaluator reviews decisions

`code/evaluation/main.py` does not import the agent's code. It recomputes metrics from the raw SQLite
files with its own rules, including its own reading of report trust and A/B contamination, which is a
different method from the agent's LLM labels; disagreements show up as failed recomputations. Per case
it checks: citations exist, belong to the case and were reported by the cutoff; every allocation is an
eligible client ad with confirmed outcomes and a passing secondary metric, within scope caps,
effective ad caps, shared caps and minimum-outcome rules (its own reading of the question); the budget
reconciles; every constraint the analyst used is supported by the question's words or a visible
record; the rationale does not tell the client not to fund something the plan funds; reported metrics
match the recomputation; numbers in the text trace back to computed fields; asks for tests, creative
work, pending results and test costs are answered; and the optimizer certificate shows no better
allocation. Verdict: FAIL for any evidence or decision violation, WARN for reasoning or coverage gaps,
PASS otherwise. Its question-intent checks (does the question ask for a test, a creative, a peer
comparison) are keyword heuristics and can raise false WARNs.

## Free-tier model routing

`agent/router.py` with `config/providers.json`. Enabled free providers: NVIDIA NIM (Nemotron Ultra, MiniMax
and others), Google Gemini (Flash, Flash-Lite, Gemma 4), Cloudflare Workers AI (gpt-oss-120b, Mistral Small
3.1; 10,000 free neurons a day on the Workers Free plan) and OpenRouter (`:free` models only). Mistral is
configured but returns 402 until its free Experiment plan is activated. Meta Muse and OpenAI are not used
(not free). Groq and Cerebras are disabled (not free for this account / no permanent free tier). No model is
hard-coded in the agent: each task (analyst, finish, correction, text labelling, vision) has an ordered
model list in the config, model IDs are resolved from each provider's live catalogue, and the router takes
the first model with quota. The run that produced `output.csv` used 8 models for the analyst; Gemini
Flash-Lite answered most cases because the stronger models were rate-limited or out of daily quota that
morning (per-model results are in `evaluation/usage_report.md` and the final report).

For every call the router skips models without a key or a needed capability, disabled providers, and
models whose per-minute or per-day request/token limits (with a 10% margin) would be exceeded; it falls
back on rate-limit, quota, auth, server and empty-output errors, pauses a model after a 429, waits when
only per-minute windows are full, and gives up on a call with an explicit error after max(6, 3 x
candidates) provider errors or 15 minutes. Usage per provider/model/day is persisted in
`code/llm_usage/quota_state.json` together with a fingerprint of each key, so resumed runs respect earlier
spending and a replaced key starts with fresh counts. Identical inputs within one run get one model call.

Token savings: no separate question-reading call (the analyst reads the question and states its
constraints in the same reply), at most 3 analyst rounds and 5 tools per round, data texts labelled once per
run in batches of 25, compact fact sheets (no nulls), one model call per identical creative window in a run,
keyframes instead of full video, and `--llm-mode resume` after interruptions.

## Reproducibility and limitations

- A live run is not deterministic. `temperature=0` and a fixed seed are sent, but hosted free-tier
  models do not guarantee identical output, and which model answers depends on the quota left at run
  time. Tool choices, constraints, wording, proposed tests and creative notes vary between runs, and so
  can allocations where the analyst states a constraint. `--llm-mode replay` reproduces a finished run.
- The LLM labels for report trust and A/B contamination decide which evidence counts. A mislabel changes
  the evidence; the labels are saved in `text_labels.json` per run and the evaluator's independent
  reading flags disagreements.
- Numeric grounding checks digits: a constraint stated only in words ("a hundred") is rejected unless
  the quote also contains the digits.
- Shared caps published on several dates: the analyst picks the cap in force at the cutoff; Python
  verifies the number is quoted, not that the date logic is right (the evaluator checks it).
- Spend is assumed to scale linearly with past results (no diminishing-returns curve in the data).
- Free-tier limits are taken from public sources (checked 2026-12-12) and may change; edit
  `config/providers.json` to match your account's limits pages.
