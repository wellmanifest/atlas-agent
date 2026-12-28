from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from sandbox_compose_check import render_compose_json, validate_rendered_sandbox  # noqa: E402


def _synthetic_compose() -> dict:
    def _svc(extra=None, networks=None):
        s = {
            "pull_policy": "never",
            "read_only": True,
            "cap_drop": ["ALL"],
            "security_opt": ["no-new-privileges:true"],
            "networks": {"atlas_internal": None} if networks is None else networks,
            "volumes": [],
            "ports": [],
            "environment": {},
        }
        if extra:
            s.update(extra)
        return s

    return {
        "networks": {"atlas_internal": {"internal": True}, "atlas_loopback": {
            "driver": "bridge", "driver_opts": {"com.docker.network.bridge.enable_ip_masquerade": "false"}}},
        "services": {
            "webrtc": _svc(),
            "llm-fixture": _svc(),
            "atlas-agent": _svc({
                "environment": {
                    "ATLAS_PARTICIPANT_VISIBLE": "true",
                    "ATLAS_AGENT_DISCLOSURE": "true",
                    "ATLAS_AWAIT_LOBBY": "true",
                    "ATLAS_BYPASS_MFA": "false",
                    "ATLAS_CONSENT_REQUIRED": "true",
                    "ATLAS_STOP_CAPTURE_ON_CONSENT_END": "true",
                    "ATLAS_SYNTHETIC_MEDIA_FIXTURE": "true",
                    "ATLAS_REDACT_CODES_AND_TOKENS": "true",
                    "ATLAS_FORWARD_SECRETS_TO_LLM": "false",
                    "ATLAS_UNSUPPORTED_ADAPTER_MODE": "no_fit_urg",
                }
            }),
            "atlas-ui": _svc(
                {"ports": [{"host_ip": "127.0.0.1", "published": "8080", "target": 8080}]},
                networks={"atlas_internal": None, "atlas_loopback": None},
            ),
        },
    }


class SandboxComposeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = json.loads((ROOT / "infra/sandbox-contract.json").read_text(encoding="utf-8"))

    def test_valid_synthetic_sandbox_passes(self) -> None:
        self.assertEqual(validate_rendered_sandbox(_synthetic_compose(), self.contract), [])

    def test_live_compose_file_passes_when_docker_available(self) -> None:
        rendered = render_compose_json(ROOT)
        if rendered is None:
            self.skipTest("docker compose unavailable")
        config = (ROOT / "infra/livekit.yaml").read_text(encoding="utf-8")
        self.assertEqual(validate_rendered_sandbox(rendered, self.contract, config), [])

    def test_rejects_a_secret_file_that_nobody_gives(self) -> None:
        bad = _synthetic_compose()
        bad["services"]["atlas-agent"]["environment"]["ATLAS_ROOM_ACCESS_CODE_FILE"] = "/run/secrets/room_access_code"
        found = validate_rendered_sandbox(bad, self.contract, "key_file: /run/secrets/livekit_keys\n")
        self.assertEqual([(f["code"], f["detail"].split()[1]) for f in found], [("ATAG-SBX-007", "atlas-agent"), ("ATAG-SBX-007", "webrtc")])
        bad["secrets"] = {"livekit_keys": {"file": "k"}, "room_access_code": {"file": "c"}}
        bad["services"]["webrtc"]["secrets"] = [{"source": "livekit_keys"}]
        bad["services"]["atlas-agent"]["secrets"] = [{"source": "room_access_code", "target": "/run/secrets/room_access_code"}]
        self.assertEqual(validate_rendered_sandbox(bad, self.contract, "key_file: /run/secrets/livekit_keys\n"), [])

    def test_rejects_a_page_network_with_a_way_out(self) -> None:
        bad = _synthetic_compose()
        bad["networks"]["atlas_loopback"] = {"driver": "bridge"}
        self.assertEqual({f["code"] for f in validate_rendered_sandbox(bad, self.contract)}, {"ATAG-SBX-003"})

    def test_rejects_public_bind_and_non_internal_network(self) -> None:
        bad = _synthetic_compose()
        bad["networks"]["atlas_internal"]["internal"] = False
        bad["services"]["atlas-ui"]["ports"][0]["host_ip"] = "0.0.0.0"
        codes = {f["code"] for f in validate_rendered_sandbox(bad, self.contract)}
        self.assertIn("ATAG-SBX-003", codes)

    def test_rejects_mutable_image_and_missing_pull_policy(self) -> None:
        bad = _synthetic_compose()
        bad["services"]["webrtc"]["image"] = "livekit/livekit-server:latest"
        bad["services"]["webrtc"]["pull_policy"] = "always"
        codes = {f["code"] for f in validate_rendered_sandbox(bad, self.contract)}
        self.assertIn("ATAG-SBX-004", codes)

    def test_rejects_privileged_docker_sock_and_host_network(self) -> None:
        bad = _synthetic_compose()
        bad["services"]["atlas-agent"]["privileged"] = True
        bad["services"]["atlas-agent"]["network_mode"] = "host"
        bad["services"]["atlas-agent"]["volumes"] = [{"source": "/var/run/docker.sock"}]
        codes = {f["code"] for f in validate_rendered_sandbox(bad, self.contract)}
        self.assertIn("ATAG-SBX-003", codes)
        self.assertIn("ATAG-SBX-005", codes)

    def test_rejects_mfa_bypass_secret_forwarding_and_execution_flag(self) -> None:
        bad = _synthetic_compose()
        bad["services"]["atlas-agent"]["environment"]["ATLAS_BYPASS_MFA"] = "true"
        bad["services"]["atlas-agent"]["environment"]["ATLAS_FORWARD_SECRETS_TO_LLM"] = "true"
        bad_contract = copy.deepcopy(self.contract)
        bad_contract["executionAuthorized"] = True
        codes = {f["code"] for f in validate_rendered_sandbox(bad, bad_contract)}
        self.assertIn("ATAG-SBX-001", codes)
        self.assertIn("ATAG-SBX-006", codes)

    def test_rejects_missing_internal_membership_extra_network_and_cap_add(self) -> None:
        missing = _synthetic_compose()
        missing["services"]["llm-fixture"]["networks"] = {}
        self.assertIn("ATAG-SBX-003", {f["code"] for f in validate_rendered_sandbox(missing, self.contract)})

        extra = _synthetic_compose()
        extra["networks"]["egress"] = {"driver": "bridge"}
        extra["services"]["atlas-agent"]["networks"]["egress"] = None
        findings = validate_rendered_sandbox(extra, self.contract)
        self.assertTrue(any("forbidden extra networks" in f["detail"] for f in findings))
        self.assertTrue(any("non-internal network" in f["detail"] for f in findings))

        caps = _synthetic_compose()
        caps["services"]["webrtc"]["cap_add"] = ["NET_ADMIN"]
        self.assertIn("ATAG-SBX-005", {f["code"] for f in validate_rendered_sandbox(caps, self.contract)})


if __name__ == "__main__":
    unittest.main()
