"""Contract tests for wellmanifest/atlas-agent (at-02)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from atlas_agent_check import load_strict_json, validate_session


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
        good["captureActive"] = False
        good["status"] = "no_fit"
        good["urgGapId"] = "urg://atlas-agent/platform-unsupported"
        self.assertEqual(validate_session(good), [])

    def test_capture_stops_without_separate_audio_or_screen_consent(self) -> None:
        bad = _example()
        bad["consents"] = {"audio": False, "screen": False, "storage": True}
        bad["captureActive"] = True
        self.assertIn("ATAG-003", _codes(bad))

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
