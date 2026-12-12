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
Router unit tests: `.venv/Scripts/python -m unittest discover -s code/tests -v`. Live provider tests
(real calls): `.venv/Scripts/python code/tests/live_providers.py`.

## How the agent works

Per request (`agent/pipeline.py: run_case`):

1. **Baseline (deterministic)** - `pipeline.baseline()`: `evidence.build()` gathers the case's scopes,
   deliveries, outcome and secondary reports, ad limits, A/B tests and video segments, keeping only
   what was reported by `as_of` (snapshots chosen by authority: signed/final/reconciled over plain
   over dashboard exports; ad limits only once effective; A/B deliveries pooled only when assignment
   notes show clean, disjoint assignment). `spec.extract_rules()` reads stated constraints;
   `allocator.allocate()` gates options (eligible client ad, confirmed outcomes, secondary metric
   confirmed and within the limit, caps) and fills caps by value per dollar, certified by an exact MILP.
2. **Fact sheet** - `facts_for()`, `derived_values()` (totals, gaps to the limit, stress figures) and
   `tool_hints()` (where extra evidence exists: completed comparisons, video segments, peer ads,
   superseded snapshots, ad-limit versions, pending results).
3. **LLM analyst loop** - `agent/analyst.py: investigate()`. The model reads the question and fact
   sheet and, for up to 3 rounds, chooses tools from `Toolbox` (`get_brief`, `get_report_history`,
   `get_ad_limits`, `get_ab_test`, `get_video_segments`, `inspect_creative` (vision model),
   `get_ad`, `get_peer_evidence`, `allocate` (re-run the certified allocator with constraints stated
   in the question), `stress_test`, `test_feasibility`). It stops when evidence is sufficient and
   returns the write-up plus which plan to use (baseline or its constrained re-allocation). Numbers
   it passes to tools must appear in the question; every plan comes from the certified allocator.
   If the analyst does not finish, the case fails visibly (no template substitution); template
   wording exists only in the explicit `--llm-mode offline`.
4. **Row assembly and validation** - `report.*`, `guard_rule()` (proposed tests must name the primary
   metric and the secondary limit), `fix_source()`, `validate()`.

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

`agent/router.py` with `config/providers.json`. Providers: NVIDIA NIM (Nemotron Ultra leads the analyst
route), Gemini (Flash-Lite; vision first, analyst fallback), NVIDIA NIM vision (testing and evaluation use under NVIDIA's trial terms), OpenRouter
(`:free` models), Mistral (used only if its live probe succeeds). Groq and Cerebras are disabled:
Cerebras no longer has a permanent free tier, and Groq was not free for the account used here. The
submitted run used only Gemini Flash-Lite (see `evaluation/usage_report.md`). Model IDs are resolved from each provider's live model list.
For every call the router takes the task's ordered model list and skips models without a key or a
needed capability, disabled providers, and models whose per-minute or per-day request/token limits
(with a 10% margin) would be exceeded; it falls back on rate-limit, quota, auth or server errors
and waits when only per-minute windows are full. Usage per provider/model/day is persisted in
`code/llm_usage/quota_state.json`, so resumed runs respect earlier spending.

Token savings: no separate question-reading call (the analyst reads the question), at most 3
analyst rounds per request and only the tools it chooses, compact fact sheets (no nulls, only relevant ads), creative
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
