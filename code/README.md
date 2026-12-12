# Campaign budget allocation agent

Recommends which ads to fund, where, and how much for each marketing request, with metrics,
creative recommendations, A/B findings or proposed tests, cited evidence and a rationale.

All numbers come from deterministic Python over the SQLite inputs. Language models (free tiers only)
read question text, describe creatives and write the explanations; they never set a number.

## Setup

Python 3.11. From the repository root:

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

## Reproduce output.csv

```bash
.venv/Scripts/python code/main.py
```

This reads `dataset/marketing_requests.csv` and writes `output.csv` at the repository root, plus
traces in `code/traces/<run_id>/`. Every model response is stored in `code/llm_cache/` and is
replayed on later runs, so the command reproduces the submitted file exactly **without any API key
or network access**. Use `--llm-mode refresh` to call the models again, or `--llm-mode offline` to
run with template wording only. If free-tier quotas run out mid-run, the agent writes
`output.partial.csv`, exits non-zero, and the same command resumes later from stored responses.

Other options: `--samples` (37 sample requests), `--cases case_01 case_02`, `--workers N`,
`--quota-status`.

## Evaluate

```bash
.venv/Scripts/python code/evaluation/main.py --output output.csv --trace-dir code/traces/<run_id>
.venv/Scripts/python code/evaluation/usage_report.py --trace-dir code/traces/<run_id>
```

Writes `code/evaluation/evaluation.md` (one verdict per scored case) and
`code/evaluation/usage_report.md`. On the samples, add
`--requests dataset/sample_marketing_requests.csv --worked dataset/sample_output.csv`.
Router unit tests: `.venv/Scripts/python -m unittest discover -s code/tests -v`.

## How the agent works

Per request (`agent/pipeline.py`):

1. **Evidence** (`agent/evidence.py`): the case's scopes, deliveries, outcome and secondary
   reports, ad limits, A/B tests and video segments, keeping only what was reported by `as_of`.
   Outcome snapshots are chosen by authority (signed/final/reconciled over plain over operational
   dashboard exports). Ad limits apply only once effective by the cutoff. Deliveries of one ad in one
   scope are pooled only when the A/B assignment notes show clean, disjoint assignment.
2. **Constraints** (`agent/spec.py`, `agent/language.py`): rules extract shared caps, minimum
   outcomes, per-unit values and test prices from the question; a model reads the question only
   when it states such a constraint, and any number it returns must appear in the question.
3. **Allocation** (`agent/allocator.py`): gate each ad/scope (eligible, client ad, confirmed
   outcomes, secondary metric confirmed and within the limit, caps), then fill caps greedily by
   value per dollar (outcomes per dollar, or net value per dollar for value goals). An exact MILP
   (scipy HiGHS) certifies every plan and takes over if a constraint ever cuts across scopes.
4. **Probes**: completed A/B tests are recomputed per arm; for creative questions the video segment
   with the most CTA clicks per 100 playbacks (compared with the opening) is found and its keyframes
   are described by a vision model once, then reused by every case that needs them.
5. **Wording** (`agent/language.py`): a model writes the rationale, test findings, proposed tests
   and creative notes from a compact fact sheet of computed values.
6. **Validation**: budget reconciliation, caps, eligibility, known source IDs, JSON shape.

### How comparisons are used

A completed comparison is used only if it was reported by the cutoff. Each arm's spend, qualifying
outcomes and secondary counts are recomputed (contaminated refill deliveries are excluded) and
reported in `arm_results`. A single element gets credit only when the test changed only that
element; otherwise the follow-up test varies exactly the claimed element and holds the rest fixed.
Proposed tests switch on the client's primary metric with the secondary limit, and when the request
gives prices, the cost of both arms plus fees is compared with the budget left after rollout.

### How the evaluator reviews decisions

`code/evaluation/main.py` does not import the agent's evidence or allocation code. It recomputes
metrics from the raw SQLite files and checks, per case: citations exist, belong to the case and were
reported by the cutoff; every allocation is an eligible client ad with confirmed outcomes and a
passing secondary metric, within scope caps, effective ad caps, shared caps and minimum-outcome
rules; the budget reconciles; reported metrics match the recomputation; numbers in the written text
trace back to computed fields; asks for tests, creative work, pending results and test costs are
answered; and the optimizer certificate shows no better allocation. Verdict: FAIL for any evidence
or decision violation, WARN for reasoning or coverage gaps, PASS otherwise.

## Free-tier model routing

`agent/router.py` with `config/providers.json`. Providers: Gemini (Flash-Lite models; reserved for
image work), NVIDIA NIM (testing and evaluation use under NVIDIA's trial terms), OpenRouter
(`:free` models), Mistral (used only if its live probe succeeds). Groq and Cerebras are disabled:
Cerebras no longer has a permanent free tier, and Groq was not free for the account used here. The
submitted run used only Gemini Flash-Lite (see `evaluation/usage_report.md`). Model IDs are resolved from each provider's live model list.
For every call the router takes the task's ordered model list and skips models without a key or a
needed capability, disabled providers, and models whose per-minute or per-day request/token limits
(with a 10% margin) would be exceeded; it falls back on rate-limit, quota, auth or server errors
and waits when only per-minute windows are full. Usage per provider/model/day is persisted in
`code/llm_usage/quota_state.json`, so resumed runs respect earlier spending.

Token savings: question reading only when a constraint is stated (about 190 of 500 requests),
one write-up call per request, compact fact sheets (no nulls, only relevant ads), creative
descriptions reused across cases (about 30 distinct images or video windows for 500 requests),
keyframes instead of full video, and stored-response replay.

## Reproducibility and limitations

- Free-tier models do not guarantee identical output for identical input, and which provider
  answers depends on quotas at run time. The stored responses make the submitted run exactly
  reproducible; `--llm-mode refresh` will produce different wording (never different numbers).
- Spend is assumed to scale linearly with past results (no diminishing-returns curve in the data).
- Snapshot authority, contamination and constraint detection rely on the dataset's wording.
- Test timing feasibility uses the secondary metric's review window plus a 3-day reporting lag.
- Free-tier limits are taken from public sources (checked 2026-12-12) and may change; edit
  `config/providers.json` to match your account's limits pages.
