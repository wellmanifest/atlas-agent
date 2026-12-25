#!/usr/bin/env python3
"""Validator for wellmanifest.atlas-agent/session/v1 (at-02)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas/atlas-agent-session.schema.json"
)
LEAK_PATTERNS = (
    re.compile(r"(?i)\b(?:access[_-]?code|passcode|pin|password|token|secret)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}"),
)


def load_strict_json(path: Path) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(token: str) -> Any:
        raise ValueError(f"invalid JSON constant: {token}")

    data = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )
    if not isinstance(data, dict):
        raise ValueError("session document must be a JSON object")
    return data


def validate_session(
    session: dict[str, Any],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> list[dict[str, str]]:
    """Validate visible meeting participant contract fail-closed."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(session),
        key=lambda err: list(err.path),
    )
    if errors:
        return [
            {"code": "ATAG-001", "detail": f"schema violation: {err.message}"}
            for err in errors
        ]

    findings: list[dict[str, str]] = []
    adapter = session["adapter"]
    status = session["status"]
    consents = session["consents"]

    if (adapter["kind"] == "unsupported" or not adapter["officialSupport"]) and (
        status not in ("no_fit", "human_gate") or session["urgGapId"] is None
    ):
        findings.append({
            "code": "ATAG-002",
            "detail": "unsupported or unofficial adapter must yield no_fit/human_gate with an urgGapId",
        })

    if session["captureActive"] and not (consents["audio"] or consents["screen"]):
        findings.append({
            "code": "ATAG-003",
            "detail": "captureActive requires explicit audio or screen consent",
        })

    for idx, line in enumerate(session["logs"]):
        if any(pat.search(line) for pat in LEAK_PATTERNS):
            findings.append({
                "code": "ATAG-004",
                "detail": f"logs[{idx}] appears to contain a meeting code or secret",
            })

    if session["lobby"]["awaitLobby"] and status == "ready":
        findings.append({
            "code": "ATAG-005",
            "detail": "session awaiting lobby cannot report status='ready'",
        })

    return findings
