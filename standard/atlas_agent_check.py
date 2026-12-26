#!/usr/bin/env python3
"""Validator for wellmanifest.atlas-agent/session/v2 (at-02)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas/atlas-agent-session.schema.json"
)
LEAK_PATTERNS = (
    # name = value, also inside JSON, a URL query or an environment variable
    re.compile(
        r"(?i)(?:\b|_)(?:(?:access|room|meeting|join)[ _-]?code|passcode|password|passwd|pwd|pin"
        r"|token|secret|api[ _-]?key|has\u0142o|kod (?:dost\u0119pu|pokoju|spotkania))"
        r"[\"']?\s*[:=]\s*\S+"
    ),
    # "room code 839201" without a separator
    re.compile(
        r"(?i)\b(?:(?:access|room|meeting|join)[ _-]?code|passcode|pin|kod (?:dost\u0119pu|pokoju|spotkania))"
        r"\s+(?:is\s+|to\s+)?\d[\d -]{2,}"
    ),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+"),  # JSON Web Token
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/@]+@"),  # user or password in a URL
)


LOCAL_ROOM_HOSTS = frozenset({"webrtc", "127.0.0.1", "localhost"})
CAPTURE_CHANNELS = ("audio", "screen", "storage")


def room_url_problem(url: str) -> str | None:
    """Say why a room address may not be recorded. The address itself is never repeated."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        _ = parts.port
    except ValueError:
        return "is not a valid URL"
    if not host or parts.scheme not in ("https", "wss", "http", "ws"):
        return "must be an https or wss address"
    if parts.scheme in ("http", "ws") and host not in LOCAL_ROOM_HOSTS:
        return "must be encrypted outside the local test room"
    if "@" in parts.netloc or "?" in url or "#" in url:
        return "must not contain a user, a query or a fragment, which can hold a code"
    return None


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

    capture = session["capture"]
    for channel in CAPTURE_CHANNELS:
        if capture[channel] and not consents[channel]:
            findings.append({
                "code": "ATAG-003",
                "detail": f"capture.{channel} requires consents.{channel}",
            })

    if any(capture.values()) and status != "ready":
        findings.append({
            "code": "ATAG-006",
            "detail": f"nothing may be captured or stored while status={status!r}",
        })

    url_problem = room_url_problem(adapter["roomUrl"])
    if url_problem:
        findings.append({"code": "ATAG-007", "detail": f"adapter.roomUrl {url_problem}"})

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
