"""Contract tests for wellmanifest/atlas-agent (at-02)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from atlas_agent_check import LEAK_PATTERNS, load_strict_json, validate_session


def _example() -> dict:
    return json.loads((ROOT / "examples/valid-session.json").read_text(encoding="utf-8"))


def _codes(session: dict) -> set[str]:
    return {item["code"] for item in validate_session(session)}


class AtlasAgentTests(unittest.TestCase):
    def test_valid_livekit_session(self) -> None:
        self.assertEqual(validate_session(_example()), [])

    def test_unsupported_adapter_requires_no_fit_or_human_gate_and_urg(self) -> None:
        bad = _example()
        bad["adapter"]["kind"] = "unsupported"
        bad["adapter"]["officialSupport"] = False
        bad["status"] = "ready"
        bad["lobby"]["awaitLobby"] = False
        self.assertIn("ATAG-002", _codes(bad))

        good = _example()
        good["adapter"]["kind"] = "unsupported"
        good["adapter"]["officialSupport"] = False
        good["capture"]["audio"] = False
        good["status"] = "no_fit"
        good["urgGapId"] = "urg://atlas-agent/platform-unsupported"
        self.assertEqual(validate_session(good), [])

    def test_each_channel_needs_its_own_consent(self) -> None:
        for channel in ("audio", "screen", "storage"):
            with self.subTest(channel=channel):
                session = _example()
                session["consents"] = {name: name != channel for name in ("audio", "screen", "storage")}
                session["capture"] = {name: name == channel for name in ("audio", "screen", "storage")}
                self.assertEqual(_codes(session), {"ATAG-003"})
                session["consents"][channel] = True
                self.assertEqual(_codes(session), set())

    def test_withdrawn_consent_stops_only_that_channel(self) -> None:
        session = _example()
        session["consents"] = {"audio": True, "screen": False, "storage": False}
        session["capture"] = {"audio": True, "screen": False, "storage": True}
        findings = validate_session(session)
        self.assertEqual([item["detail"] for item in findings], ["capture.storage requires consents.storage"])

    def test_nothing_is_captured_outside_a_ready_session(self) -> None:
        for status in ("waiting_lobby", "no_fit", "human_gate", "stopped"):
            for channel in ("audio", "screen", "storage"):
                with self.subTest(status=status, channel=channel):
                    session = _example()
                    session["status"] = status
                    session["consents"] = dict.fromkeys(("audio", "screen", "storage"), True)
                    session["capture"] = {name: name == channel for name in ("audio", "screen", "storage")}
                    self.assertEqual(_codes(session), {"ATAG-006"})
                    session["capture"][channel] = False
                    self.assertEqual(_codes(session), set())

    def test_room_address_never_holds_a_code(self) -> None:
        for url in ("https://rtc.example.invalid/rooms/a", "wss://rtc.example.invalid", "ws://webrtc:7880"):
            with self.subTest(url=url):
                session = _example()
                session["adapter"]["roomUrl"] = url
                self.assertEqual(_codes(session), set())
        for url in (
            "https://rtc.example.invalid/j/1?pwd=k7Qz",
            "https://rtc.example.invalid/j/1#k7Qz",
            "https://user:k7Qz@rtc.example.invalid/j/1",
            "ws://rtc.example.invalid/j/1",
            "javascript:k7Qz",
            "https://[k7Qz",
            "k7Qz",
        ):
            with self.subTest(url=url):
                session = _example()
                session["adapter"]["roomUrl"] = url
                findings = validate_session(session)
                self.assertEqual({item["code"] for item in findings}, {"ATAG-007"})
                self.assertNotIn("k7Qz", str(findings))

    def test_log_patterns(self) -> None:
        for line in (
            '{"passcode": "839201"}',
            "join https://rtc.example.invalid/j/1?pwd=abc123",
            "room code 839201",
            "Meeting code is 839 201",
            "kod dost\u0119pu: 839201",
            "kod spotkania 839201",
            "has\u0142o: tajne",
            "LIVEKIT_API_KEY=abc",
            "wss://user:abc@rtc.example.invalid",
            "got eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2ln",
            "Authorization: Bearer abcdefgh12",
        ):
            with self.subTest(leak=line):
                self.assertTrue(any(pattern.search(line) for pattern in LEAK_PATTERNS))
        for line in (
            "joined room with redacted access code",
            "error code: 403",
            "token expired",
            "access code accepted",
            "shipping: 12 frames",
            "opened https://rtc.example.invalid/rooms/a",
        ):
            with self.subTest(safe=line):
                self.assertFalse(any(pattern.search(line) for pattern in LEAK_PATTERNS))

    def test_forbids_leaked_codes_hidden_agent_mfa_bypass_and_lobby_skip(self) -> None:
        leaked = _example()
        leaked["logs"] = ["connecting with passcode=123456"]
        self.assertIn("ATAG-004", _codes(leaked))

        raw_key = _example()
        raw_key["adapter"]["accessCode"] = "123456"
        self.assertIn("ATAG-001", _codes(raw_key))

        hidden = _example()
        hidden["participant"]["visible"] = False
        self.assertIn("ATAG-001", _codes(hidden))

        mfa = _example()
        mfa["lobby"]["bypassMfa"] = True
        self.assertIn("ATAG-001", _codes(mfa))

        skip_lobby = _example()
        skip_lobby["lobby"]["awaitLobby"] = True
        skip_lobby["status"] = "ready"
        self.assertIn("ATAG-005", _codes(skip_lobby))

    def test_strict_json_rejects_duplicate_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dup.json"
            p.write_text('{"sessionId":"a","sessionId":"b"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                load_strict_json(p)


if __name__ == "__main__":
    unittest.main()
