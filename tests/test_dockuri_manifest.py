"""Zero-skip conformance and live-invocation tests for standard/dockuri.json."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STANDARD_DIR = ROOT / "standard"
if str(STANDARD_DIR) not in sys.path:
    sys.path.insert(0, str(STANDARD_DIR))

MANIFEST_PATH = ROOT / "standard" / "dockuri.json"


def _load_strict(path: Path) -> dict:
    def unique_object(pairs: list[tuple[str, object]]) -> dict:
        result: dict = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _load_module_from_path(rel_path: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(f"atag_manifest_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _sample_matrix() -> dict:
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
            }
        ],
        "llmProviders": [
            {
                "id": "offline-fixture",
                "mode": "local_fixture",
                "officialSupport": True,
                "redactsCodesAndTokens": True,
                "forwardsSecretKeys": False,
            }
        ],
        "executionAuthorized": False,
    }


def _sample_compose() -> dict:
    def _svc(extra=None, networks=None):
        service = {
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
            service.update(extra)
        return service

    return {
        "networks": {
            "atlas_internal": {"internal": True},
            "atlas_loopback": {
                "driver": "bridge",
                "driver_opts": {"com.docker.network.bridge.enable_ip_masquerade": "false"},
            },
        },
        "services": {
            "webrtc": _svc(),
            "llm-fixture": _svc(),
            "atlas-agent": _svc(
                {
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
                }
            ),
            "atlas-ui": _svc(
                {"ports": [{"host_ip": "127.0.0.1", "published": "8080", "target": 8080}]},
                networks={"atlas_internal": None, "atlas_loopback": None},
            ),
        },
    }


class AtlasAgentDockuriManifestTests(unittest.TestCase):
    def test_manifest_is_closed_pure_and_non_authoritative(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "wellmanifest-atlas-agent")
        self.assertEqual(manifest["repository"], "https://github.com/wellmanifest/atlas-agent")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertEqual(len(ops), 5)
        ids = [op["id"] for op in ops]
        uris = [op["uri"] for op in ops]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(uris), len(set(uris)))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://wellmanifest-atlas-agent/"))
            self.assertTrue(op["uri"].endswith("/v1"))
            self.assertTrue(op["effects"])
            self.assertTrue(set(op["effects"]).issubset({"pure", "read"}))
            self.assertEqual(op["inputSchema"]["type"], "object")
            self.assertIs(op["inputSchema"]["additionalProperties"], False)
            self.assertEqual(op["outputSchema"]["type"], "object")
            self.assertIs(op["outputSchema"]["additionalProperties"], False)

        by_id = {op["id"]: op for op in ops}
        join_props = by_id["plan_atlas_agent_wizard_join"]["outputSchema"]["properties"]
        self.assertEqual(join_props["schema"]["const"], "wellmanifest.atlas-agent/join-plan/v1")
        self.assertIs(join_props["accessCodeLogged"]["const"], False)
        self.assertIs(join_props["leakFreeLogs"]["const"], True)
        self.assertIs(join_props["joinPromise"]["const"], False)
        self.assertIs(join_props["executionAuthorized"]["const"], False)

    def test_runtime_refs_resolve_and_invoke_all_five_operations(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        resolved: dict[str, object] = {}
        for op in manifest["operations"]:
            rel_path, symbol = op["runtimeRef"].split(":", 1)
            self.assertTrue(rel_path.startswith("standard/"), rel_path)
            module = _load_module_from_path(rel_path)
            target = getattr(module, symbol, None)
            self.assertTrue(callable(target), f"{op['runtimeRef']} is not callable")
            resolved[op["id"]] = target

        check_url = resolved["check_atlas_agent_room_url"]
        assert callable(check_url)
        self.assertIsNone(check_url("https://meet.example.com/room-1"))
        self.assertIsInstance(check_url("http://meet.example.com/room-1"), str)

        session_doc = json.loads((ROOT / "examples/valid-session.json").read_text(encoding="utf-8"))
        validate_session = resolved["validate_atlas_agent_session"]
        assert callable(validate_session)
        self.assertEqual(validate_session(session_doc), [])

        matrix = _sample_matrix()
        validate_matrix = resolved["validate_atlas_agent_adapter_matrix"]
        assert callable(validate_matrix)
        self.assertEqual(validate_matrix(matrix), [])

        plan_join = resolved["plan_atlas_agent_wizard_join"]
        assert callable(plan_join)
        plan = plan_join(
            matrix,
            {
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
            },
        )
        self.assertEqual(plan["schema"], "wellmanifest.atlas-agent/join-plan/v1")
        self.assertIs(plan["accessCodeLogged"], False)
        self.assertIs(plan["leakFreeLogs"], True)
        self.assertIs(plan["joinPromise"], False)
        self.assertIs(plan["executionAuthorized"], False)

        contract = json.loads((ROOT / "infra/sandbox-contract.json").read_text(encoding="utf-8"))
        validate_sandbox = resolved["validate_atlas_agent_rendered_sandbox"]
        assert callable(validate_sandbox)
        self.assertEqual(validate_sandbox(_sample_compose(), contract), [])


if __name__ == "__main__":
    unittest.main()
