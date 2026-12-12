# Token usage and cost

Run: `20261212T194117` over 500 requests (LLM mode `replay`).

All model calls used free tiers only (no paid plans, no local models), so the billed cost is **$0.00**. Output tokens include visible output; reasoning tokens reported by the provider are listed separately where available.

## Totals

- Model calls behind the outputs: **656** (2 made in this run, the rest replayed from stored responses of earlier runs)
- Input tokens: **794,425**; output tokens: **251,648**; total: **1,046,073**
- Average per request: 2,092 tokens, 1.31 calls
- Estimated cost: **$0.00** total, **$0.00** per request (free tiers)

## By provider and model

| Provider | Model | Calls | Input tokens | Output tokens | Reasoning tokens | Invalid-JSON retries | Cost (USD) |
|---|---|---|---|---|---|---|---|
| gemini | `gemini-3.1-flash-lite` | 334 | 386,672 | 125,439 | 0 | 0 | 0.00 |
| gemini | `gemini-3.5-flash-lite` | 322 | 407,753 | 126,209 | 0 | 0 | 0.00 |

## By task

| Task | Calls | Input tokens | Output tokens | Purpose |
|---|---|---|---|---|
| compose | 500 | 692,996 | 229,257 | write the rationale, test findings and creative notes from computed facts |
| interpret | 118 | 31,843 | 17,814 | read constraints stated in the question (only when one is stated) |
| observe | 38 | 69,586 | 4,577 | describe a creative still or video window (reused across cases) |

## Free-tier limits relied on

Limits are the conservative values in `code/config/providers.json`; the router stays under them with a safety margin and falls back between providers.

- **groq** (disabled): Disabled: on 2026-12-12 the account owner found Groq was not free for their account, although public sources described a free tier. Not used for any call in the submitted run.
- **gemini** (enabled): Free tier, limits per model per project, daily reset at midnight Pacific. gemini-3.8-flash is 20/day (confirmed by a 429 on 2026-12-12). Reserved for image and video work; text tasks use it only as a late fallback.
- **nvidia** (enabled): Free hosted API, about 40 requests/min per account (unpublished; 35 used here). NVIDIA's API trial terms allow testing and evaluation use, not production.
- **openrouter** (enabled): Only ':free' models. 50 requests/day and 20/min shared across all free models without purchased credits (official pricing page). Buying credits is a paid step and is not used.
- **mistral** (enabled): Free mode limits are unpublished and some reports say chat calls return 402 until billing is enabled. Used only if the live probe succeeds; a 402 disables it for the run.
- **cerebras** (disabled): Disabled: no permanent free tier as of 2026-12 (one-time trial credit that requires a payment card).
