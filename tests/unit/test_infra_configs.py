"""Infra sanity without Docker: configs parse, images are pinned, ports match docs."""

from __future__ import annotations

import json

import yaml

from tests.helpers import ROOT

INFRA = ROOT / "infra"


def test_livekit_yaml_template():
    cfg = yaml.safe_load((INFRA / "livekit" / "livekit.yaml").read_text(encoding="utf-8"))
    assert cfg["port"] == 7880
    assert cfg["rtc"]["port_range_start"] == 50000
    assert cfg["rtc"]["port_range_end"] == 60000
    assert cfg["rtc"]["tcp_port"] == 7881
    assert cfg["redis"]["address"] == "127.0.0.1:6379"
    assert "${LIVEKIT_API_KEY}" in cfg["keys"]


def test_sip_yaml_template():
    cfg = yaml.safe_load((INFRA / "livekit" / "sip.yaml").read_text(encoding="utf-8"))
    assert cfg["sip_port"] == 5060
    assert cfg["rtp_port"] == "10000-20000"
    assert cfg["redis"]["address"] == "127.0.0.1:6379"  # MUST share livekit's redis
    assert cfg["ws_url"].startswith("ws://")


def test_egress_yaml_template():
    cfg = yaml.safe_load((INFRA / "livekit" / "egress.yaml").read_text(encoding="utf-8"))
    assert cfg["s3"]["force_path_style"] is True  # R2 compatibility
    assert cfg["redis"]["address"] == "127.0.0.1:6379"


def test_prod_compose_pinned_and_host_networked():
    compose = yaml.safe_load((INFRA / "docker-compose.prod.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert {"redis", "livekit", "sip", "egress", "worker", "dashboard", "caddy"} <= set(services)

    for name, svc in services.items():
        image = svc.get("image")
        if image:
            assert ":" in image and not image.endswith(":latest"), f"{name} must pin a tag"
    for name in ("livekit", "sip", "egress", "worker", "caddy", "redis"):
        assert services[name].get("network_mode") == "host", f"{name} needs host networking"
    assert services["egress"]["profiles"] == ["recording"]
    assert services["postgres"]["profiles"] == ["local-db"]


def test_trunk_templates_are_valid_json():
    for name in ("inbound-trunk", "outbound-trunk", "dispatch-rule"):
        payload = json.loads((INFRA / "sip" / f"{name}.template.json").read_text(encoding="utf-8"))
        assert payload
    inbound = json.loads((INFRA / "sip" / "inbound-trunk.template.json").read_text("utf-8"))
    assert inbound["trunk"]["numbers"] == ["${INBOUND_NUMBER_E164}"]
    rule = json.loads((INFRA / "sip" / "dispatch-rule.template.json").read_text("utf-8"))
    assert rule["room_config"]["agents"][0]["agent_name"] == "${LIVEKIT_AGENT_NAME}"
    assert rule["rule"]["dispatchRuleIndividual"]["roomPrefix"] == "call-"


def test_caddyfile_and_ci_exist():
    caddy = (INFRA / "caddy" / "Caddyfile").read_text(encoding="utf-8")
    assert "reverse_proxy 127.0.0.1:7880" in caddy
    assert "reverse_proxy 127.0.0.1:3000" in caddy
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert {"lint", "test-sqlite", "dashboard", "test-postgres"} <= set(ci["jobs"])


def test_dockerfiles_bake_models_and_standalone():
    worker = (INFRA / "Dockerfile.worker").read_text(encoding="utf-8")
    assert "download-files" in worker  # model weights baked at build
    assert "python:3.11-slim" in worker
    dash = (INFRA / "Dockerfile.dashboard").read_text(encoding="utf-8")
    assert "standalone" in dash
