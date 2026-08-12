# India compliance checklist (TRAI · DLT · DPDP)

> This is an engineering checklist, **not legal advice**. Before the first
> outbound campaign, get one hour with telecom counsel.

## TCCCPR / TRAI (voice calls)

| Requirement | Status in this stack |
|---|---|
| **AI-caller disclosure** at call start | ✅ hard-coded: the greeting is scripted (`persona.greeting_text`), never LLM-generated; Ananya introduces herself as an AI assistant |
| Honest answer to "are you AI?" | ✅ hard rule #1 in the system prompt |
| **140-series** numbers for promotional calls | ☐ buy/assign when running promo campaigns |
| **160-series** for transactional/service calls | ☐ the safer default for reservation-line use |
| **DLT registration** (Principal Entity + telemarketer linkage) | ☐ register via any operator DLT portal before outbound |
| Consent records for outbound numbers | ☐ store consent timestamps with your lead source; keep exports |
| DND scrubbing for outbound | ☐ scrub lists before campaigns |
| Penalties | up to ₹10 lakh + number blacklisting — treat cold promo calling as high-risk |

**Low-risk path (recommended first):** inbound reservation lines and
explicit-consent service callbacks — exactly what the Spice Route demo does.

## DPDP Act 2023 (personal data)

| Requirement | Status in this stack |
|---|---|
| Notice/consent for **recording** | ☐ if you set `RECORDING_ENABLED=true`, add a recording line to the greeting |
| Data locality preference | ✅ Mumbai VM + Supabase `ap-south-1`; Sarvam is India-hosted. Gemini via **Vertex `asia-south1`** keeps LLM traffic in-region (AI Studio dev keys may process elsewhere — fine for dev, use Vertex in prod) |
| Purpose limitation | ✅ transcripts/leads/bookings are per-tenant rows used for the service itself |
| Deletion on request | procedure: delete the `calls`/`transcripts` rows + the R2 recording object; `recording_url` nulls with it |
| Retention | set an R2 lifecycle rule (30 days suggested) for recordings; DB retention is your policy — document it per client |

## Voice cloning (when you add it)

- Written consent from the voice owner before cloning (keep the consent file).
- The AI disclosure already covers "this is not a human" — keep it even with a
  cloned voice, especially with a cloned voice.
- Inworld/Resemble watermarking features are a selling point for wary clients.

## Operational hygiene

- `DASHBOARD_TOKEN`: long random value in prod; dashboard sits behind Caddy TLS.
- Secrets live only in `.env` on the VM (never in git — `.gitignore` covers it).
- Call recordings default **off**; enable per client contract, not globally.
- Per-call `error` column + structured logs give you an audit trail per call id.
