# Architecture

## Components

| Piece | Tech | Where |
|---|---|---|
| Transport | LiveKit (WebRTC + SIP bridge) | Cloud sandbox (dev) / self-hosted Mumbai VM (prod) |
| Worker | Python `livekit-agents` 1.6.x, uv, Python 3.11 | `src/voiceagents/worker.py` |
| STT | Sarvam Saarika v2.5 (`hi-IN`, Hinglish) · AssemblyAI (en) · Deepgram nova-3 (fallback) | provider factory |
| LLM | Gemini 2.5 Flash-Lite (AI Studio dev / Vertex `asia-south1` prod via `GOOGLE_GENAI_USE_VERTEXAI`) | provider factory |
| TTS | Inworld TTS-1.5 (voice id = clone slot) · Sarvam Bulbul (premium Indic) | provider factory |
| Turn taking | Silero VAD + LiveKit multilingual turn-detector model (local ONNX, supports Hindi) | prewarm |
| DB | Postgres + pgvector (Supabase or compose) · SQLite for keyless dev/tests | `src/voiceagents/db/` |
| Dashboard | Next.js 15, postgres.js in server components, token gate | `dashboard/` |
| Telephony | Plivo Zentrunk ⇄ LiveKit SIP service | `infra/sip/`, `docs/telephony.md` |

## Call lifecycle

1. **Dispatch** — inbound SIP call hits the trunk; the dispatch rule creates room
   `call-<caller>_<id>` and dispatches agent `voice-agent` (or: browser/playground
   room; or console mode).
2. **Tenant resolution** (`agent/session_factory.py`) — job metadata `agent_id`/
   `agent_slug` → SIP called-number → `DEFAULT_AGENT_SLUG`. Loads the `agents` row
   (persona, provider_config JSONB, tools_enabled, voice_id) and **inserts the
   `calls` row immediately**.
3. **Session build** — provider factory constructs STT/LLM/TTS from config with
   fallback chains (`FallbackAdapter`); missing key ⇒ skip fallback / mock per
   `MOCK_PROVIDERS` (auto|always|never). Latency knobs from config
   (`latency.*`: dynamic endpointing 0.35–2.5 s, preemptive generation, barge-in,
   false-interruption resume, 15 s away-timeout).
4. **Greeting** — `TenantAgent.on_enter` speaks the tenant's scripted greeting
   verbatim (TRAI AI-disclosure is not left to the LLM).
5. **Turns** — STT stream → turn detector → LLM (tools) → `tts_node` override
   normalizes text (₹/numbers/dates/phones → words, per-clause hi/en) → TTS.
   Slow tools say a filler ("Ek second…") before hitting the DB.
6. **Metrics** — `conversation_item_added` (per-turn EOU / STT / LLM TTFT /
   TTS TTFB / e2e, ms) + `session_usage_updated` (per provider/model tokens,
   audio seconds, characters) accumulate in `MetricsRecorder`.
7. **Finalize** (`agent/finalize.py`) — registered as a **job shutdown callback**
   so it runs on every exit path (end_call, hangup, transfer, SIGTERM, crash):
   transcripts + latency p50s + provider usage + **₹ cost** persist first; then an
   LLM summary + disposition (strict JSON) fills `calls.summary`; then optional
   Langfuse flush. Idempotent, 15 s bounded.

## ₹ metering

`config/rates.yaml` maps `provider/model` → unit rates (INR or USD × `USD_INR`).
`compute_cost(usage, seconds)` prices STT audio-minutes, LLM tokens (with a
cached-input discount — Gemini implicit caching), TTS characters, plus
duration lines: `telephony/plivo` (SIP calls only) and `infra/self`.
Unknown models cost ₹0 + WARN — metering can never crash finalize. The dashboard
reads `cost_breakdown` verbatim; margin = billed (client rate × minutes) − cost.

## Multi-tenancy

One worker serves every tenant: `clients` → `agents` rows hold persona prompt,
provider config, tools subset, voice id, inbound DID. Adding a client = one seed
YAML + KB markdown folder; no code. Booking capacity/slots are per-agent config.

## Keyless matrix (what runs with nothing configured)

| Layer | Keyless behavior |
|---|---|
| STT/LLM/TTS | deterministic mocks against real livekit base classes |
| Turn detection | local ONNX model (downloaded once) or VAD fallback |
| DB | SQLite via the same repositories (vector → lexical search) |
| RAG | tokenized lexical scoring (Devanagari-safe) |
| Metering | mock rate-card lines → real ₹ figures on the dashboard |
| Dashboard | typed fixtures (`DASHBOARD_DEMO_DATA=1` or no DB URL) |
| E2E proof | `tasks.py demo` (scripted), `tasks.py console` (mic), pytest suite |
