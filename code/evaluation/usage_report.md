# Token usage and cost

Run: `20261213T052916` over 500 requests (LLM mode `resume`).

All model calls used free tiers only (no paid plans, no local models), so the billed cost is **$0.00**. Output tokens include visible output; reasoning tokens reported by the provider are listed separately where available. Calls whose reply failed the schema (and were retried on another model) are included in the call and token counts, because their tokens were spent.

## Totals

- Model calls behind the outputs: **1041** (63 made in this run, the rest replayed from stored responses of earlier runs)
- Input tokens: **3,147,821**; output tokens: **583,900**; total: **3,731,721**
- Average per request: 7,463 tokens, 2.08 calls
- Estimated cost: **$0.00** total, **$0.00** per request (free tiers)

## By provider and model

| Provider | Model | Calls | Input tokens | Output tokens | Reasoning tokens | of which schema-invalid replies | Cost (USD) |
|---|---|---|---|---|---|---|---|
| gemini | `gemini-3.5-flash-lite` | 389 | 1,076,748 | 138,878 | 0 | 0 | 0.00 |
| gemini | `gemini-3.1-flash-lite` | 352 | 1,004,200 | 133,788 | 0 | 0 | 0.00 |
| nvidia | `nvidia/nemotron-3-ultra-550b-a55b` | 129 | 554,622 | 196,597 | 146,910 | 3 | 0.00 |
| gemini | `gemma-4-31b-it` | 88 | 194,077 | 35,816 | 0 | 0 | 0.00 |
| cloudflare | `@cf/openai/gpt-oss-120b` | 31 | 122,288 | 27,453 | 0 | 0 | 0.00 |
| openrouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | 25 | 105,946 | 39,713 | 29,812 | 0 | 0.00 |
| gemini | `gemini-3.5-flash` | 11 | 33,776 | 3,349 | 0 | 0 | 0.00 |
| gemini | `gemini-3.6-flash` | 10 | 31,886 | 3,202 | 0 | 0 | 0.00 |
| nvidia | `thinkingmachines/inkling-2-small` | 4 | 21,565 | 2,919 | 1,791 | 0 | 0.00 |
| nvidia | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 2 | 2,713 | 2,185 | 1,618 | 0 | 0.00 |

## By task

| Task | Calls | Input tokens | Output tokens | Purpose |
|---|---|---|---|---|
| agent | 860 | 2,595,144 | 506,250 | analyst loop: choose tools, read their results, decide, and write the final answer |
| agent_correct | 91 | 311,555 | 34,906 | correction after Python's answer check found a mismatch (at most 2 per case) |
| agent_finish | 13 | 55,761 | 14,591 | finish-only call when the analyst used all rounds without a final answer |
| classify_assignments | 8 | 10,948 | 6,920 | read A/B assignment notes: clean, contaminated or unclear |
| classify_definitions | 6 | 5,331 | 5,112 | read report measurement definitions: how far each count can be trusted |
| observe | 63 | 169,082 | 16,121 | vision: describe an ad image or time-labelled video frames |

## Free-tier limits relied on

Limits are the conservative values in `code/config/providers.json`; the router stays under them with a safety margin and falls back between providers.

- **groq** (disabled): Disabled: on 2026-12-12 the account owner found Groq was not free for their account, although public sources described a free tier. Not used for any call in the submitted run.
- **gemini** (enabled): Free tier, limits per model per project, daily reset at midnight Pacific. gemini-3.8-flash is 20/day (confirmed by a 429 on 2026-12-12). Reserved for image and video work; text tasks use it only as a late fallback. Gemma 4 and the 3.5/3.6/3.7/2.5 Flash models were added 2026-12-12 with conservative, unverified limits.
- **nvidia** (enabled): Free hosted API. Observed on 2026-12-12: about 10-11 successful Nemotron Ultra calls/min before HTTP 429 (not the ~40/min often quoted), Mistral Large timeouts over 120 s, GLM empty outputs on long JSON. Limit set to 12/min. NVIDIA's API trial terms allow testing and evaluation use, not production.
- **openrouter** (enabled): Only ':free' models. 50 requests/day and 20/min shared across all free models without purchased credits (official pricing page). Buying credits is a paid step and is not used.
- **mistral** (enabled): Free mode limits are unpublished and some reports say chat calls return 402 until billing is enabled. Used only if the live probe succeeds; a 402 disables it for the run.
- **cerebras** (disabled): Disabled: no permanent free tier as of 2026-12 (one-time trial credit that requires a payment card).
- **cloudflare** (enabled): Workers AI free allocation: 10,000 neurons per day (UTC), no card. On the Workers Free plan, requests beyond it fail instead of being billed. tpd 200,000 is a conservative estimate of what 10,000 neurons buy on gpt-oss-120b; a 'neurons' error marks the provider used up for the day. Checked 2026-12-13: gpt-oss-120b and Mistral Small 3.1 answered a cost-per-order check correctly, Llama 3.3 70B and Llama 4 Scout did not.
- **meta** (disabled): Meta Muse direct API (key from dev.meta.ai). Disabled: the account owner confirmed on 2026-12-13 that it is not free, so it is never used (free-only rule). The free Muse Ember is on OpenRouter (meta/muse-ember-1.1:free).
