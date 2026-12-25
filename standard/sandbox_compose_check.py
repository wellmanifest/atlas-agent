#!/usr/bin/env python3
"""Offline validator for wellmanifest.atlas-agent/sandbox-compose/v1 (atag-01)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_ENV_BOOLS = {
    "ATLAS_PARTICIPANT_VISIBLE": "true",
    "ATLAS_AGENT_DISCLOSURE": "true",
    "ATLAS_AWAIT_LOBBY": "true",
    "ATLAS_BYPASS_MFA": "false",
    "ATLAS_CONSENT_REQUIRED": "true",
    "ATLAS_STOP_CAPTURE_ON_CONSENT_END": "true",
    "ATLAS_SYNTHETIC_MEDIA_FIXTURE": "true",
    "ATLAS_REDACT_CODES_AND_TOKENS": "true",
    "ATLAS_FORWARD_SECRETS_TO_LLM": "false",
}


def validate_rendered_sandbox(
    compose_doc: dict[str, Any],
    contract: dict[str, Any],
) -> list[dict[str, str]]:
    """Validate rendered Docker Compose JSON against atag-01 security invariants."""
    findings: list[dict[str, str]] = []

    def fail(code: str, detail: str) -> None:
        findings.append({"code": code, "detail": detail})

    if contract.get("schema") != "wellmanifest.atlas-agent/sandbox-compose/v1":
        fail("ATAG-SBX-001", "invalid sandbox contract schema")
    if contract.get("executionAuthorized") is not False:
        fail("ATAG-SBX-001", "executionAuthorized must be false")
    if contract.get("liveRoomVerified") is not False:
        fail("ATAG-SBX-001", "liveRoomVerified must be false until verified live")

    services = compose_doc.get("services") or {}
    expected_services = set(contract.get("services") or [])
    if set(services.keys()) != expected_services:
        fail("ATAG-SBX-002", f"services mismatch: got={sorted(services)} expected={sorted(expected_services)}")

    networks = compose_doc.get("networks") or {}
    internal_name = (contract.get("networks") or {}).get("internal")
    if not internal_name or (networks.get(internal_name) or {}).get("internal") is not True:
        fail("ATAG-SBX-003", f"network {internal_name!r} must set internal=true")

    for name, svc in sorted(services.items()):
        if "image" in svc:
            fail("ATAG-SBX-004", f"service {name} must not declare mutable image tag")
        if svc.get("pull_policy") != "never":
            fail("ATAG-SBX-004", f"service {name} must set pull_policy='never'")
        if svc.get("read_only") is not True:
            fail("ATAG-SBX-005", f"service {name} must set read_only=true")
        if svc.get("cap_drop") != ["ALL"]:
            fail("ATAG-SBX-005", f"service {name} must drop ALL capabilities")
        if "no-new-privileges:true" not in (svc.get("security_opt") or []):
            fail("ATAG-SBX-005", f"service {name} must set no-new-privileges:true")
        if svc.get("privileged") is True:
            fail("ATAG-SBX-005", f"service {name} must not run privileged")
        if svc.get("network_mode") == "host":
            fail("ATAG-SBX-003", f"service {name} must not use host networking")
        for vol in svc.get("volumes") or []:
            src = vol.get("source", "") if isinstance(vol, dict) else str(vol)
            if "docker.sock" in src:
                fail("ATAG-SBX-005", f"service {name} must not mount docker.sock")
        for port in svc.get("ports") or []:
            if not isinstance(port, dict) or port.get("host_ip") != "127.0.0.1":
                fail("ATAG-SBX-003", f"service {name} port must bind 127.0.0.1 only")

    agent_env = (services.get("atlas-agent") or {}).get("environment") or {}
    for key, expected in REQUIRED_ENV_BOOLS.items():
        if str(agent_env.get(key)) != expected:
            fail("ATAG-SBX-006", f"atlas-agent env {key} must equal {expected!r}")
    if agent_env.get("ATLAS_UNSUPPORTED_ADAPTER_MODE") != "no_fit_urg":
        fail("ATAG-SBX-006", "atlas-agent must map unsupported adapters to no_fit_urg")

    return findings


def render_compose_json(root: Path = DEFAULT_ROOT) -> dict[str, Any] | None:
    """Render compose.yaml to JSON via docker compose if installed."""
    if shutil.which("docker") is None:
        return None
    env = dict(os.environ)
    env.setdefault("ATLAS_WEBRTC_BUILD_CONTEXT", "./infra")
    env.setdefault("ATLAS_LLM_FIXTURE_BUILD_CONTEXT", "./infra")
    env.setdefault("ATLAS_AGENT_BUILD_CONTEXT", "./infra")
    env.setdefault("ATLAS_UI_BUILD_CONTEXT", "./infra")
    raw = subprocess.check_output(
        ["docker", "compose", "-f", str(root / "compose.yaml"), "config", "--format", "json"],
        env=env,
        text=True,
    )
    return json.loads(raw)
