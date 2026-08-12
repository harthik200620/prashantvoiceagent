# Telephony runbook — Plivo Zentrunk ⇄ LiveKit SIP

Everything here activates once you have a funded Plivo account. Until then the
platform runs browser/console calls only. Costs: Plivo India outbound ≈ ₹0.60/min
per-second billed [estimate — confirm on your Plivo rate sheet and set
`RATE_TELEPHONY_INR_PER_MIN` in `.env`].

## 0. Prerequisites

- Plivo account with Indian KYC completed (business documents required for +91 DIDs).
- A LiveKit endpoint the trunk can reach:
  - **LiveKit Cloud** (fastest): your project's SIP host looks like
    `<subdomain>.sip.livekit.cloud` — shown under Project → SIP.
  - **Self-hosted** (Mumbai VM): `LIVEKIT_SIP_HOST` = the VM's public IP/host,
    SIP service listening on 5060 (see docs/deploy-mumbai.md; open 5060 +
    10000–20000/udp, ideally restricted to Plivo's signaling IPs).

## 1. Plivo — origination (inbound calls → LiveKit)

Zentrunk → **Inbound Trunks** → Create:
- Primary URI: `${LIVEKIT_SIP_HOST};transport=tcp`
  (use `;transport=tls` later if you enable secure trunking).

## 2. Plivo — termination (outbound calls from LiveKit)

Zentrunk → **Outbound Trunks** → Create → attach a **Credentials List**:
- username: 5–20 alphanumeric; password: 5–20 chars incl. one special from `~!@#$%^&*()+`.
- Note the trunk domain `<trunk_id>.zt.plivo.com`.

Fill `.env`: `PLIVO_TRUNK_DOMAIN`, `PLIVO_TERMINATION_USERNAME`,
`PLIVO_TERMINATION_PASSWORD`.

## 3. Buy the +91 DID and attach it

Phone Numbers → Buy (DLT/KYC prerequisites apply) → Number Configuration →
Application Type = **Zentrunk** → select your inbound trunk.

Plivo displays numbers **without** `+` (`91XXXXXXXXXX`); LiveKit uses E.164
**with** `+`. Set `.env` `INBOUND_NUMBER_E164=+91XXXXXXXXXX` and put the same
value in the tenant (`agents.inbound_number`, via `db/seeds/spice_route/tenant.yaml`
+ `uv run tasks.py seed`) so inbound calls resolve to the right tenant.

## 4. LiveKit — trunks + dispatch rule

```bash
uv run tasks.py trunks --dry-run   # renders infra/generated/*.json from .env
uv run tasks.py trunks --apply     # inbound trunk → dispatch rule → outbound trunk
```

The dispatch rule creates room `call-<caller>_<rand>` per call and dispatches the
agent named `voice-agent` (`LIVEKIT_AGENT_NAME` — must match the worker). If the
python API ever drifts, apply the same rendered files with the CLI:
`lk sip inbound|dispatch|outbound create infra/generated/<file>.json`.

## 5. Inbound test call

1. Worker running (`tasks.py dev-agent` against Cloud, or the VM stack).
2. Call the DID from a mobile. Expect: Ananya's greeting < 2 s after answer.
3. Verify:
   - self-host: `docker compose -f infra/docker-compose.prod.yml logs sip | grep INVITE`
     — check the SDP offers **PCMU/8000** (G.711 μ-law; the expected Zentrunk codec).
   - dashboard: the call row appears with direction `inbound`, caller number,
     ₹ cost including the telephony line, latency p50s.
4. Barge-in test: interrupt Ananya mid-sentence — she must stop within ~0.5 s.

## 6. Outbound test call

```bash
lk sip participant create \
  --trunk-id <outbound_trunk_id> \
  --call-to "+91XXXXXXXXXX" \
  --room outbound-test
```
(or `CreateSIPParticipant` via API with `sip_trunk_id`, `sip_call_to`, `room_name`;
dispatch the agent into the same room with metadata `{"agent_slug": "spice-route/reception", "direction": "outbound"}`).

## 7. Transfers

`transfer_to_human` uses SIP REFER (`TransferSIPParticipantRequest`) to move the
caller to `transfer.phone_number` from the tenant config. **Enable REFER on the
Plivo trunk** (support ticket if not exposed in the console). Warm transfer
(`beta.workflows.WarmTransferTask`) is config-gated for a later phase.

## 8. TRAI / DLT compliance checklist (see docs/compliance-india.md for detail)

- [ ] DLT Principal Entity registration (via any access-provider portal) BEFORE outbound campaigns.
- [ ] Number series: **140-xx** for promotional, **160-xx** for transactional/service calls.
- [ ] Consent records for every outbound number; scrub against DND.
- [ ] AI disclosure at call start — already hard-coded in the scripted greeting.
- [ ] Recording disclosure if `RECORDING_ENABLED` (add a line to the greeting).
- Inbound + explicit-consent service calls are the low-risk path; avoid cold
  promo calling until DLT registration is complete.
