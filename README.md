# Voice Agents — self-hosted voice-agent platform for India

Production-grade, multi-tenant voice-agent stack targeting **≤ ₹2/min all-in**:
LiveKit Agents orchestration · Sarvam Saarika STT (Hinglish) / AssemblyAI (English) ·
Gemini 2.5 Flash-Lite · Inworld TTS · Plivo SIP (PSTN) · Postgres + pgvector ·
per-call **₹ cost + latency metering** · Next.js dashboard. Ships with a complete
restaurant demo tenant (**Spice Route**, Bengaluru).

```
Caller (browser mic / PSTN via Plivo SIP)
   │
LiveKit (Cloud sandbox for dev · self-hosted Mumbai VM for prod) + SIP service
   │
Agent worker (Python, livekit-agents)
   ├─ session factory: dispatch/DID → tenant config (DB) → AgentSession
   ├─ Silero VAD + multilingual turn detector · barge-in · filler acks
   ├─ STT/LLM/TTS provider factory + fallback chains (+ mocks, keyless)
   ├─ TTS normalizer (₹1,50,000 → "one lakh fifty thousand rupees" / hi)
   ├─ tools: search_kb · book_table · lookup_booking · capture_lead ·
   │         transfer_to_human · end_call        → Postgres
   └─ finalize: transcript + latency p50s + ₹ cost + LLM summary → calls row
   │
Postgres + pgvector (Supabase free tier or compose) ── Next.js dashboard
```

## Quickstart A — zero keys, zero accounts (5 minutes)

Everything below runs on a fresh clone with **no API keys, no Docker**:

```bash
uv run tasks.py setup      # deps + .env from the example
uv run tasks.py migrate    # SQLite schema (./dev.db)
uv run tasks.py seed       # Spice Route tenant: menu KB, near-capacity slots
uv run tasks.py demo       # scripted Hinglish call: RAG → booking → ₹ metering
uv run tasks.py console    # talk over your mic/speakers (mock voices beep)
uv run tasks.py verify     # full keyless battery: lint + 90+ tests + seeds + configs
uv run tasks.py dashboard-dev   # http://localhost:3000 (token: change-me, demo data)
```

Mock mode is automatic (`MOCK_PROVIDERS=auto`): any provider whose key is missing
is replaced by a deterministic mock, so the entire pipeline — VAD, turn detection,
tools, DB writes, cost metering, summaries — runs and is tested offline.

## Quickstart B — real voice in the browser (free tiers, ~30 minutes)

Get free keys, paste into `.env`, done. All of these have $0 tiers:

| Key | Where | Used for |
|---|---|---|
| `LIVEKIT_URL` / `API_KEY` / `API_SECRET` | cloud.livekit.io → project → Settings/Keys | transport (sandbox: ~5k min/mo) |
| `GOOGLE_API_KEY` | aistudio.google.com | Gemini LLM + embeddings |
| `SARVAM_API_KEY` | dashboard.sarvam.ai (₹1,000 credit) | Hinglish STT (Saarika) |
| `INWORLD_API_KEY` | platform.inworld.ai (Base64 key) | TTS (set `INWORLD_VOICE_ID`) |
| `ASSEMBLYAI_API_KEY` | assemblyai.com | English STT (optional) |
| `DATABASE_URL` | supabase.com → project → Connect → **session pooler (5432)**, `postgresql+asyncpg://…` | shared Postgres |
| `DASHBOARD_DATABASE_URL` | same, as plain `postgresql://…` | dashboard reads |

```bash
uv run tasks.py migrate            # now runs against Supabase
uv run tasks.py seed               # embeds the KB (Gemini) → vector search
uv run tasks.py download-files     # turn-detector weights (one-time)
uv run tasks.py dev-agent          # worker connects to LiveKit Cloud
```

Then open **Agents playground** from your LiveKit Cloud project and talk to
Ananya with your mic: real STT/LLM/TTS, real bookings and ₹ costs on the
dashboard (`uv run tasks.py dashboard-dev`).

Language: the demo tenant is Hinglish (Saarika STT). For English-only, edit
`db/seeds/spice_route/tenant.yaml` → `stt: {provider: assemblyai}` and
`persona.language_policy: en`, then `uv run tasks.py seed`.

Cloned voice (excluded from this build by design): create a voice clone in the
Inworld portal later and paste its id into `INWORLD_VOICE_ID` or the tenant's
`agent.voice_id` — nothing else changes.

## Quickstart C — real phone calls + production

1. **Phone calls (Plivo)** — [docs/telephony.md](docs/telephony.md): Zentrunk
   trunks, `uv run tasks.py trunks --dry-run|--apply`, DID purchase, test-call
   checklist, TRAI/DLT compliance.
2. **Mumbai VM** — [docs/deploy-mumbai.md](docs/deploy-mumbai.md): single-VM
   docker-compose (LiveKit + SIP + worker + dashboard + Caddy TLS), firewall
   table, backups. `uv run tasks.py deploy` once `DEPLOY_HOST` is set.

## Repo map

```
src/voiceagents/        agent worker: worker.py, agent/ (session+providers+prompts),
                        tools/, tts_norm/, rag/, metering/, db/, testing/ (mocks+demo)
db/                     migrate.py, migrations/{postgres,sqlite}/, seeds/spice_route/
dashboard/              Next.js 15 dashboard (calls · bookings · leads · ₹ margin)
infra/                  docker-compose.prod.yml, livekit/sip/egress configs, Dockerfiles
scripts/                telephony/create_trunks.py, vm/, ci/pg_smoke.py
docs/                   architecture · telephony · deploy-mumbai · cost-model · compliance
tests/                  unit + integration (all keyless; CI runs them + a pgvector job)
```

`uv run tasks.py --list` shows every task. Docs index: [docs/architecture.md](docs/architecture.md),
[docs/cost-model.md](docs/cost-model.md), [docs/compliance-india.md](docs/compliance-india.md).
