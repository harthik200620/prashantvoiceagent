#!/usr/bin/env python3
"""Render LiveKit SIP trunk + dispatch-rule payloads from .env and (optionally) apply them.

    uv run tasks.py trunks --dry-run   # render infra/generated/*.json and print them
    uv run tasks.py trunks --apply     # create inbound trunk -> dispatch rule -> outbound trunk

--apply talks to LIVEKIT_URL with LIVEKIT_API_KEY/SECRET (works against LiveKit
Cloud or the self-hosted server). If the python API shapes drift, the rendered
JSON files are still valid for the lk CLI:
    lk sip inbound create infra/generated/inbound-trunk.json
    lk sip dispatch create infra/generated/dispatch-rule.json
    lk sip outbound create infra/generated/outbound-trunk.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "infra" / "sip"
GENERATED = ROOT / "infra" / "generated"


def _env_map() -> dict[str, str]:
    from voiceagents.config import get_settings

    s = get_settings()
    return {
        "INBOUND_NUMBER_E164": s.inbound_number_e164,
        "PLIVO_TRUNK_DOMAIN": s.plivo_trunk_domain,
        "PLIVO_TERMINATION_USERNAME": s.plivo_termination_username,
        "PLIVO_TERMINATION_PASSWORD": s.plivo_termination_password,
        "LIVEKIT_AGENT_NAME": s.livekit_agent_name,
        "INBOUND_TRUNK_ID": "${INBOUND_TRUNK_ID}",  # filled during --apply
    }


def render(env: dict[str, str]) -> dict[str, dict]:
    GENERATED.mkdir(exist_ok=True)
    out: dict[str, dict] = {}
    for name in ("inbound-trunk", "outbound-trunk", "dispatch-rule"):
        raw = (TEMPLATES / f"{name}.template.json").read_text(encoding="utf-8")
        rendered = Template(raw).safe_substitute(env)
        (GENERATED / f"{name}.json").write_text(rendered, encoding="utf-8")
        out[name] = json.loads(rendered)
    return out


def _missing(env: dict[str, str]) -> list[str]:
    required = ["INBOUND_NUMBER_E164", "PLIVO_TRUNK_DOMAIN", "PLIVO_TERMINATION_USERNAME"]
    return [k for k in required if not env.get(k) or env[k].startswith("${")]


async def apply(payloads: dict[str, dict]) -> None:
    from livekit import api

    lkapi = api.LiveKitAPI()
    try:
        inbound_info = payloads["inbound-trunk"]["trunk"]
        inbound = await lkapi.sip.create_sip_inbound_trunk(
            api.CreateSIPInboundTrunkRequest(
                trunk=api.SIPInboundTrunkInfo(
                    name=inbound_info["name"], numbers=list(inbound_info["numbers"])
                )
            )
        )
        print(f"inbound trunk created: {inbound.sip_trunk_id}")

        rule_payload = payloads["dispatch-rule"]
        rule = await lkapi.sip.create_sip_dispatch_rule(
            api.CreateSIPDispatchRuleRequest(
                name=rule_payload["name"],
                trunk_ids=[inbound.sip_trunk_id],
                rule=api.SIPDispatchRule(
                    dispatch_rule_individual=api.SIPDispatchRuleIndividual(room_prefix="call-")
                ),
                room_config=api.RoomConfiguration(
                    agents=[
                        api.RoomAgentDispatch(
                            agent_name=rule_payload["room_config"]["agents"][0]["agent_name"],
                            metadata="{}",
                        )
                    ]
                ),
            )
        )
        print(f"dispatch rule created: {rule.sip_dispatch_rule_id}")

        outbound_info = payloads["outbound-trunk"]["trunk"]
        outbound = await lkapi.sip.create_sip_outbound_trunk(
            api.CreateSIPOutboundTrunkRequest(
                trunk=api.SIPOutboundTrunkInfo(
                    name=outbound_info["name"],
                    address=outbound_info["address"],
                    numbers=list(outbound_info["numbers"]),
                    auth_username=outbound_info["auth_username"],
                    auth_password=outbound_info["auth_password"],
                )
            )
        )
        print(f"outbound trunk created: {outbound.sip_trunk_id}")
    finally:
        await lkapi.aclose()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    env = _env_map()
    payloads = render(env)
    print(f"rendered -> {GENERATED}/")
    for name, payload in payloads.items():
        print(f"\n--- {name}.json ---")
        print(json.dumps(payload, indent=2))

    if args.dry_run:
        gaps = _missing(env)
        if gaps:
            print(f"\nNOTE: fill these in .env before --apply: {', '.join(gaps)}")
        return

    gaps = _missing(env)
    if gaps:
        raise SystemExit(f"cannot --apply, missing env: {', '.join(gaps)}")
    try:
        await apply(payloads)
    except Exception as e:  # API drift or auth issues → the files still work with lk
        print(f"\npython API apply failed ({e}).", file=sys.stderr)
        print("Fallback — run with the lk CLI:", file=sys.stderr)
        for cmd in (
            "lk sip inbound create infra/generated/inbound-trunk.json",
            "lk sip dispatch create infra/generated/dispatch-rule.json  # set trunk_ids first",
            "lk sip outbound create infra/generated/outbound-trunk.json",
        ):
            print(f"  {cmd}", file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
