# Production deploy — single Mumbai VM

One VM runs everything: LiveKit server + SIP + Redis + worker + dashboard +
Caddy (TLS), with Postgres either on-box (`--profile local-db`) or on Supabase.

## Sizing & provider

- 4 vCPU / 8 GB RAM / 80 GB SSD handles ~30–50 concurrent calls (the heavy work
  is in the provider APIs, not the VM).
- Options: AWS ap-south-1 (Mumbai), DigitalOcean BLR, E2E Networks. ₹2,500–4,500/mo.
- You need a public IPv4 and (for TLS) two DNS A records:
  `LIVEKIT_DOMAIN` (e.g. `lk.example.in`) and `DASHBOARD_DOMAIN` → VM IP.

## Ports (opened by `scripts/vm/provision.sh` via ufw)

| Port | Proto | Purpose |
|---|---|---|
| 22 | tcp | ssh (restrict source in the cloud firewall) |
| 80, 443 | tcp | Caddy: ACME + dashboard + LiveKit wss |
| 7881 | tcp | WebRTC over TCP |
| 443 | udp | TURN/UDP (only if TURN enabled later) |
| 50000–60000 | udp | WebRTC RTP |
| 5060 | udp+tcp | SIP signaling — restrict to Plivo IPs after signup |
| 10000–20000 | udp | SIP RTP |

## First deploy

```bash
# on the VM
bash <(curl -fsSL https://raw.githubusercontent.com/<you>/<repo>/main/scripts/vm/provision.sh)  # or copy the repo first
cd /opt/voiceagents && git clone <repo> . 
cp .env.example .env && nano .env      # prod values below
bash scripts/vm/deploy.sh              # renders configs (envsubst) + compose up --build
```

Prod `.env` essentials:

```
ENV=prod  LOG_JSON=true  MOCK_PROVIDERS=never
LIVEKIT_URL=ws://127.0.0.1:7880
LIVEKIT_API_KEY=<random 16+ chars>   LIVEKIT_API_SECRET=<random 32+ chars>
LIVEKIT_SIP_HOST=<vm public ip or sip.example.in>
DATABASE_URL=postgresql+asyncpg://...        # Supabase session pooler (5432) or
                                             # postgresql+asyncpg://postgres:<pw>@127.0.0.1:5432/voiceagents with --profile local-db
DASHBOARD_DATABASE_URL=postgresql://...
DOMAIN/LIVEKIT_DOMAIN/DASHBOARD_DOMAIN=...
GOOGLE_GENAI_USE_VERTEXAI=true  GOOGLE_CLOUD_PROJECT=...  GOOGLE_CLOUD_LOCATION=asia-south1
# + provider keys, DASHBOARD_TOKEN (long random), RATE_TELEPHONY_INR_PER_MIN
```

First time only: migrations + seed from inside the worker container (printed by
deploy.sh). Then run `uv run tasks.py trunks --apply` (from anywhere with the
prod LIVEKIT_* env) and follow docs/telephony.md.

## Day-2

- **Update:** `uv run tasks.py deploy` from your machine (`DEPLOY_HOST` set), or
  `bash scripts/vm/deploy.sh` on the VM. Compose restart policy + Docker's
  systemd unit handle reboots.
- **Recording:** set `RECORDING_ENABLED=true` + S3/R2 creds → deploy.sh brings up
  the egress profile automatically.
- **Backups (local-db only):** nightly `pg_dump` to R2:
  `docker compose -f infra/docker-compose.prod.yml exec postgres pg_dump -U postgres voiceagents | gzip > backup.sql.gz`
  (cron + `rclone` to R2; Supabase paid tiers include backups — the free tier does NOT).
- **Logs:** `docker compose -f infra/docker-compose.prod.yml logs -f worker` —
  JSON lines with `call_id` on every record; per-call economics live in the
  `calls` table / dashboard.
- **TURN (optional):** only needed for callers on very restrictive networks.
  Enable `turn:` in `infra/livekit/livekit.yaml` with a TLS cert per LiveKit's
  TURN docs; SIP/PSTN calls never need it.
- **Supabase free-tier caveat:** projects pause after 7 idle days — fine for dev,
  use a paid tier or the on-box `--profile local-db` Postgres for production.

## Scale-out later

- More concurrent calls: raise VM size first (worker is I/O bound), then split
  the worker onto a second VM pointing at the same `LIVEKIT_URL`/DB.
- Phase-4 cost collapse (self-hosted STT/TTS on a rented GPU) plugs in as new
  provider factory entries — the per-tenant config already supports arbitrary
  provider names.
