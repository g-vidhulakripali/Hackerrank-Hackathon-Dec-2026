# Token usage and cost

Run: `20261212T215040` over 500 requests (LLM mode `replay`).

All model calls used free tiers only (no paid plans, no local models), so the billed cost is **$0.00**. Output tokens include visible output; reasoning tokens reported by the provider are listed separately where available.

## Totals

- Model calls behind the outputs: **1336** (1056 made in this run, the rest replayed from stored responses of earlier runs)
- Input tokens: **3,643,612**; output tokens: **1,032,027**; total: **4,675,639**
- Average per request: 9,351 tokens, 2.67 calls
- Estimated cost: **$0.00** total, **$0.00** per request (free tiers)

## By provider and model

| Provider | Model | Calls | Input tokens | Output tokens | Reasoning tokens | Invalid-JSON retries | Cost (USD) |
|---|---|---|---|---|---|---|---|
| nvidia | `nvidia/nemotron-3-ultra-550b-a55b` | 490 | 1,485,336 | 720,254 | 542,542 | 15 | 0.00 |
| nvidia | `minimaxai/minimax-m3.1-flash` | 390 | 1,167,233 | 105,905 | 0 | 1 | 0.00 |
| gemini | `gemma-4-31b-it` | 255 | 555,576 | 84,913 | 0 | 4 | 0.00 |
| gemini | `gemini-3.1-flash-lite` | 82 | 163,886 | 23,279 | 0 | 0 | 0.00 |
| gemini | `gemini-3.5-flash-lite` | 57 | 123,402 | 12,849 | 0 | 0 | 0.00 |
| openrouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | 23 | 67,647 | 39,610 | 31,141 | 1 | 0.00 |
| gemini | `gemini-3.5-flash` | 14 | 33,019 | 3,922 | 0 | 0 | 0.00 |
| nvidia | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 11 | 10,580 | 9,621 | 8,518 | 0 | 0.00 |
| openrouter | `meta/muse-ember-1.1:free` | 10 | 24,064 | 26,588 | 23,806 | 0 | 0.00 |
| nvidia | `mistralai/mistral-large-4-1t-a52b` | 3 | 10,007 | 4,859 | 2,999 | 0 | 0.00 |
| gemini | `gemini-3.6-flash` | 1 | 2,862 | 227 | 0 | 0 | 0.00 |

## By task

| Task | Calls | Input tokens | Output tokens | Purpose |
|---|---|---|---|---|
| agent | 1247 | 3,501,415 | 1,005,503 |  |
| agent_finish | 12 | 37,987 | 7,882 |  |
| observe | 77 | 104,210 | 18,642 | describe a creative still or video window (reused across cases) |

## Free-tier limits relied on

Limits are the conservative values in `code/config/providers.json`; the router stays under them with a safety margin and falls back between providers.

- **groq** (disabled): Disabled: on 2026-12-12 the account owner found Groq was not free for their account, although public sources described a free tier. Not used for any call in the submitted run.
- **gemini** (enabled): Free tier, limits per model per project, daily reset at midnight Pacific. gemini-3.8-flash is 20/day (confirmed by a 429 on 2026-12-12). Reserved for image and video work; text tasks use it only as a late fallback. Gemma 4 and the 3.5/3.6/3.7/2.5 Flash models were added 2026-12-12 with conservative, unverified limits.
- **nvidia** (enabled): Free hosted API. Observed on 2026-12-12: about 10-11 successful Nemotron Ultra calls/min before HTTP 429 (not the ~40/min often quoted), Mistral Large timeouts over 120 s, GLM empty outputs on long JSON. Limit set to 12/min. NVIDIA's API trial terms allow testing and evaluation use, not production.
- **openrouter** (enabled): Only ':free' models. 50 requests/day and 20/min shared across all free models without purchased credits (official pricing page). Buying credits is a paid step and is not used.
- **mistral** (enabled): Free mode limits are unpublished and some reports say chat calls return 402 until billing is enabled. Used only if the live probe succeeds; a 402 disables it for the run.
- **cerebras** (disabled): Disabled: no permanent free tier as of 2026-12 (one-time trial credit that requires a payment card).
