# Cost model & ₹ metering

Every call's cost is computed at finalize time and stored on the `calls` row
(`cost_inr` + `cost_breakdown`), from **actual provider usage** — not estimates:

```
usage  = session_usage_updated events  (tokens / audio seconds / characters per provider/model)
cost   = Σ line_cost(usage, rate_card) + duration_lines(call minutes)
margin = clients.billing_rate_inr_per_min × minutes − cost
```

## Rate card — `config/rates.yaml`

Keys are `provider/model` exactly as usage events report them. Units:
`audio_minute` (STT), `tokens` (LLM; cached input gets `cached_in_multiplier`),
`characters` (TTS), `minute` (telephony + infra, applied from call duration —
telephony only for SIP calls). USD rates convert at `usd_inr` (env `USD_INR`
overrides). Unknown models cost ₹0 and log a WARN — update the card when you
add a provider.

Env overrides: `USD_INR`, `RATE_TELEPHONY_INR_PER_MIN` (set this the day you
know your actual Plivo India rate).

## The target stack, priced (at ₹88/$)

| Line | Hindi launch stack | ₹/min |
|---|---|---|
| STT | Sarvam Saarika (₹30/hr) | 0.50 |
| LLM | Gemini 2.5 Flash-Lite (~18k in / 300 out tokens/min, cache discount) | ~0.15 |
| TTS | Inworld TTS-1.5 Mini @ $5/M chars, ~500 chars/min | ~0.22 |
| Telephony | Plivo [estimate — verify] | 0.60 |
| Infra | VM amortized at ~30k min/mo | 0.10 |
| **Total** | | **≈ ₹1.57** |

A regression test pins this: the shipped rate card must price a 1-minute Hindi
call between ₹1.2 and ₹2.0 (`tests/unit/test_rates.py`).

## Tier traps to watch (from the original research)

- **Inworld $5/M chars is the enterprise tier** — on-demand is $25/M (→ TTS
  ₹1.1/min, still inside budget for English, tight for Hindi). Set the card to
  YOUR tier the day you sign up.
- **AssemblyAI bills websocket session time**, not audio time — the plugin
  manages connections, but watch the first invoices.
- **FX drift:** ~70% of cost is USD-denominated; ₹95/$ adds ~8%. `USD_INR` is a
  single env knob so you can re-price instantly.
- **Gemini caching:** the system prompt's static prefix is byte-stable per
  tenant precisely so implicit caching hits; `prompt_cached_tokens` shows up in
  usage and gets the discounted rate.

## Where to see it

- Dashboard `/calls`: month-to-date minutes, cost, billed, gross margin, and
  actual ₹/min vs the ₹2 target; per-call breakdown on the detail page.
- SQL: `select date_trunc('day', started_at), sum(cost_inr), sum(duration_s)/60.0
  from calls group by 1 order by 1 desc;`

## Cheaper later (already plumbed)

Phase-4 (self-hosted faster-whisper + Chatterbox on a rented GPU) = add two
provider entries in the factory + two rate-card lines (~₹0.05–0.15/min STT,
~₹0.03–0.10/min TTS) → all-in ≈ ₹1/min at sustained volume. The per-tenant
`provider_config` migrates one tenant at a time.
