from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from adapter_matrix import plan_wizard_join, validate_adapter_matrix  # noqa: E402


def _matrix() -> dict:
    return {
        "schema": "wellmanifest.atlas-agent/adapter-matrix/v1",
        "messengers": [
            {
                "id": "livekit-local",
                "verifiedHosts": ["webrtc", "127.0.0.1"],
                "officialSupport": True,
                "supportsLobby": True,
                "supportsMfaHandoff": True,
                "supportsPublish": True,
                "supportsSubscribe": True,
                "accessCodeAllowed": True,
                "status": "supported",
            },
            {
                "id": "meet-unofficial",
                "verifiedHosts": ["unofficial.example.invalid"],
                "officialSupport": False,
                "supportsLobby": False,
                "supportsMfaHandoff": False,
                "supportsPublish": False,
                "supportsSubscribe": False,
                "accessCodeAllowed": False,
                "status": "unsupported",
            },
        ],
        "llmProviders": [
            {
                "id": "offline-fixture",
                "mode": "local_fixture",
                "officialSupport": True,
                "redactsCodesAndTokens": True,
                "forwardsSecretKeys": False,
            },
            {
                "id": "remote-model",
                "mode": "remote_explicit",
                "officialSupport": True,
                "redactsCodesAndTokens": True,
                "forwardsSecretKeys": False,
            },
        ],
        "executionAuthorized": False,
    }


def _req(**overrides) -> dict:
    doc = {
        "roomUrl": "ws://webrtc:7880/isolated-test-room",
        "accessCodePresent": True,
        "role": "assistant",
        "consents": {"audio": True, "screen": False, "remoteLlm": False},
        "awaitLobby": True,
        "bypassMfa": False,
        "mfaRequired": False,
        "requirePublish": True,
        "requireSubscribe": True,
        "llmProviderId": "offline-fixture",
        "logs": ["joined lobby request"],
    }
    doc.update(overrides)
    return doc


class AdapterMatrixTests(unittest.TestCase):
    def test_valid_matrix_and_lobby_join_plan(self) -> None:
        matrix = _matrix()
        self.assertEqual(validate_adapter_matrix(matrix), [])
        plan = plan_wizard_join(matrix, _req())
        self.assertEqual(plan["status"], "waiting_lobby")
        self.assertFalse(plan["joinPromise"])
        self.assertFalse(plan["accessCodeLogged"])
        self.assertFalse(plan["executionAuthorized"])

    def test_unsupported_host_and_unofficial_adapter_return_no_fit_urg(self) -> None:
        for url in ("https://unknown.example.invalid/room", "https://unofficial.example.invalid/room"):
            plan = plan_wizard_join(_matrix(), _req(roomUrl=url))
            self.assertEqual(plan["status"], "no_fit")
            self.assertTrue(plan["urgGapId"].startswith("urg:atlas-agent:adapter-gap:"))
            self.assertFalse(plan["joinPromise"])

    def test_plain_ws_outside_local_sandbox_returns_no_fit(self) -> None:
        plan = plan_wizard_join(_matrix(), _req(roomUrl="ws://example.invalid/room"))
        self.assertEqual(plan["status"], "no_fit")
        self.assertEqual(plan["reason"], "unverified_room_url")

    def test_remote_llm_requires_explicit_consent(self) -> None:
        denied = plan_wizard_join(_matrix(), _req(llmProviderId="remote-model"))
        self.assertEqual(denied["status"], "no_fit")
        self.assertEqual(denied["reason"], "remote_llm_consent_missing")
        allowed = plan_wizard_join(
            _matrix(),
            _req(llmProviderId="remote-model", awaitLobby=False, consents={"audio": True, "screen": False, "remoteLlm": True}),
        )
        self.assertEqual(allowed["status"], "ready")

    def test_refuses_leaked_code_and_mfa_bypass(self) -> None:
        leak = plan_wizard_join(_matrix(), _req(logs=["access_code=998877"]))
        self.assertEqual(leak["status"], "refused_secret_leak")
        mfa = plan_wizard_join(_matrix(), _req(bypassMfa=True))
        self.assertEqual(mfa["status"], "refused_mfa_bypass")

    def test_rejects_wildcard_host_and_duplicate_or_unofficial_supported_entry(self) -> None:
        bad = copy.deepcopy(_matrix())
        bad["messengers"][0]["verifiedHosts"].append("*.example.invalid")
        bad["messengers"][1]["status"] = "supported"
        codes = {f["code"] for f in validate_adapter_matrix(bad)}
        self.assertIn("ATAG-MTX-003", codes)


if __name__ == "__main__":
    unittest.main()
