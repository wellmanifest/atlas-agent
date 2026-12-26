#!/usr/bin/env python3
"""Adapter matrix validator and join-wizard planner with URG fallback (atag-02)."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

from atlas_agent_check import LEAK_PATTERNS

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas/adapter-matrix.schema.json"
_HOST_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
_LOCAL_WS_HOSTS = frozenset({"webrtc", "127.0.0.1", "localhost"})


def validate_adapter_matrix(
    matrix: dict[str, Any],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> list[dict[str, str]]:
    """Validate messenger and LLM adapter matrix fail-closed."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(matrix), key=lambda e: list(e.path))
    if errors:
        return [{"code": "ATAG-MTX-001", "detail": f"schema violation: {e.message}"} for e in errors]

    findings: list[dict[str, str]] = []
    seen_m: set[str] = set()
    for entry in matrix["messengers"]:
        eid = entry["id"]
        if eid in seen_m:
            findings.append({"code": "ATAG-MTX-002", "detail": f"duplicate messenger id: {eid}"})
        seen_m.add(eid)
        if entry["status"] == "supported" and not entry["officialSupport"]:
            findings.append({"code": "ATAG-MTX-003", "detail": f"supported messenger {eid} requires officialSupport=true"})
        if entry["status"] == "supported" and not entry["verifiedHosts"]:
            findings.append({"code": "ATAG-MTX-003", "detail": f"supported messenger {eid} requires verifiedHosts"})
        for host in entry["verifiedHosts"]:
            if not _HOST_RE.match(host) or ".." in host:
                findings.append({"code": "ATAG-MTX-003", "detail": f"invalid verified host {host!r} in {eid}"})

    seen_l: set[str] = set()
    for llm in matrix["llmProviders"]:
        lid = llm["id"]
        if lid in seen_l:
            findings.append({"code": "ATAG-MTX-002", "detail": f"duplicate llm provider id: {lid}"})
        seen_l.add(lid)
        if llm["mode"] != "unsupported" and not llm["officialSupport"]:
            findings.append({"code": "ATAG-MTX-003", "detail": f"active llm {lid} requires officialSupport=true"})

    return findings


def plan_wizard_join(
    matrix: dict[str, Any],
    request: dict[str, Any],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> dict[str, Any]:
    """Compute a deterministic, leak-free join plan or no_fit + URG gap."""
    matrix_findings = validate_adapter_matrix(matrix, schema_path=schema_path)
    if matrix_findings:
        raise ValueError(f"invalid adapter matrix: {matrix_findings[0]['code']}: {matrix_findings[0]['detail']}")

    def _result(
        status: str,
        reason: str,
        *,
        adapter_id: str | None = None,
        urg_gap_id: str | None = None,
    ) -> dict[str, Any]:
        return {
            "schema": "wellmanifest.atlas-agent/join-plan/v1",
            "status": status,
            "reason": reason,
            "adapterId": adapter_id,
            "urgGapId": urg_gap_id,
            "accessCodeLogged": False,
            "leakFreeLogs": True,
            "joinPromise": False,
            "executionAuthorized": False,
        }

    for idx, line in enumerate(request.get("logs") or []):
        if any(pat.search(str(line)) for pat in LEAK_PATTERNS):
            return _result("refused_secret_leak", f"logs[{idx}] contains a meeting code or secret")

    if request.get("bypassMfa") is not False:
        return _result("refused_mfa_bypass", "bypassMfa must be false")

    parsed = urlsplit(str(request.get("roomUrl") or ""))
    host = (parsed.hostname or "").lower()
    scheme = (parsed.scheme or "").lower()
    if not host or scheme not in ("https", "wss", "ws") or (scheme == "ws" and host not in _LOCAL_WS_HOSTS):
        return _result("no_fit", "unverified_room_url", urg_gap_id="urg:atlas-agent:adapter-gap:unverified-url")

    adapter = next((m for m in matrix["messengers"] if host in m["verifiedHosts"]), None)
    if adapter is None or adapter["status"] != "supported" or not adapter["officialSupport"]:
        return _result("no_fit", "unsupported_messenger_host", urg_gap_id=f"urg:atlas-agent:adapter-gap:{host}")

    if request.get("accessCodePresent") and not adapter["accessCodeAllowed"]:
        return _result("no_fit", "access_code_unsupported", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:code-gap:{adapter['id']}")

    role = request.get("role")
    consents = request.get("consents") or {}
    if role not in ("observer", "assistant", "presenter"):
        return _result("refused_invalid_role", "unknown_participant_role", adapter_id=adapter["id"])
    if request.get("requirePublish") and (not adapter["supportsPublish"] or not (consents.get("audio") or consents.get("screen"))):
        return _result("no_fit", "publish_capability_or_consent_missing", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:cap-gap:{adapter['id']}:publish")
    if request.get("requireSubscribe") and not adapter["supportsSubscribe"]:
        return _result("no_fit", "subscribe_capability_missing", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:cap-gap:{adapter['id']}:subscribe")

    llm_id = request.get("llmProviderId")
    llm = next((item for item in matrix["llmProviders"] if item["id"] == llm_id), None)
    if llm is None or llm["mode"] == "unsupported" or not llm["officialSupport"]:
        return _result("no_fit", "unsupported_llm_provider", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:llm-gap:{llm_id or 'none'}")
    if llm["mode"] == "remote_explicit" and not consents.get("remoteLlm"):
        return _result("no_fit", "remote_llm_consent_missing", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:consent-gap:llm:{llm_id}")

    if request.get("mfaRequired") and not adapter["supportsMfaHandoff"]:
        return _result("human_gate", "mfa_handoff_required", adapter_id=adapter["id"], urg_gap_id=f"urg:atlas-agent:mfa-gap:{adapter['id']}")

    if adapter["supportsLobby"] and request.get("awaitLobby", True):
        return _result("waiting_lobby", "awaiting_host_admission", adapter_id=adapter["id"])
    return _result("ready", "supported_official_adapter", adapter_id=adapter["id"])
