#!/usr/bin/env python3
"""Start compose.yaml for real, with invented parts, and check the conditions of atag-01.

    python3 tests/sandbox/run.py [--report]

Needs Docker on linux/amd64. It uses its own Compose project, port, keys and code, and removes only those.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "tests/sandbox"
REPORT = ROOT / "docs/evidence/atag-01-report.json"
sys.path.insert(0, str(ROOT / "standard"))
from sandbox_compose_check import validate_rendered_sandbox  # noqa: E402

PROJECT = f"atag01-check-{os.getpid()}"
FILES = ["-f", str(ROOT / "compose.yaml"), "-f", str(HERE / "commands.yaml")]
# A whole token. Only "eyJ" also occurs in the random identifiers of LiveKit.
JWT_SHAPE = re.compile(r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}")
OUT = "import socket; socket.create_connection(('1.1.1.1', 443), 3)"

JWT_FIXTURE_COMMAND = (
    "from secrets import token_urlsafe; from livekit import api; "
    "print(api.AccessToken('fixture', token_urlsafe(32)).with_identity('fixture').to_jwt())"
)


def run(*command, env=None, ok=(0,), timeout=300):
    done = subprocess.run(command, env=env, text=True, capture_output=True, timeout=timeout)
    if ok is not None and done.returncode not in ok:
        raise RuntimeError(f"{' '.join(command[:12])}: exit {done.returncode}\n{(done.stdout + done.stderr)[-3000:]}")
    return done


def check(folder):
    started, passed = time.monotonic(), []

    def note(name):
        passed.append(name)
        print(f"PASS {time.monotonic() - started:5.1f} s  {name}", flush=True)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = str(probe.getsockname()[1])
    secret, code = secrets.token_hex(24), secrets.token_hex(8)
    for name, value in (("keys", f"sandbox: {secret}\n"), ("code", code + "\n")):
        (folder / name).write_text(value)
        (folder / name).chmod(0o600)
    env = {**os.environ, "ATLAS_UI_PORT": port, "ATLAS_RUNTIME_USER": f"{os.getuid()}:{os.getgid()}",
           "ATLAS_LIVEKIT_KEYS_PATH": str(folder / "keys"), "ATLAS_ROOM_ACCESS_CODE_PATH": str(folder / "code"),
           "ATLAS_WEBRTC_BUILD_CONTEXT": str(HERE / "webrtc"),
           **{f"ATLAS_{part}_BUILD_CONTEXT": str(HERE / "fixture") for part in ("LLM_FIXTURE", "AGENT", "UI")}}
    compose = lambda *args, **kwargs: run("docker", "compose", "-p", PROJECT, *FILES, *args, env=env, **kwargs)
    events = lambda text: [json.loads(line[line.index("{"):]) for line in text.splitlines() if "{" in line and line.rstrip().endswith("}")]

    def host(part):
        done = run("docker", "run", "--rm", "--network", f"{PROJECT}_atlas_internal", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
                   "--user", env["ATLAS_RUNTIME_USER"], "-e", "ATLAS_ROOM_URL=ws://webrtc:7880", "-e", "ATLAS_ROOM_NAME=isolated-test-room",
                   "-e", "ATLAS_LIVEKIT_KEYS_FILE=/keys", "-e", "ATLAS_ROOM_ACCESS_CODE_FILE=/code",
                   "-v", f"{folder}/keys:/keys:ro", "-v", f"{folder}/code:/code:ro", f"{PROJECT}-atlas-agent", "host", part, ok=None, timeout=90)
        found = events(done.stdout)
        for event in found:
            if "passed" in event:
                note(event["passed"])
        if done.returncode:
            agent = compose("logs", "--no-color", "--tail", "40", "atlas-agent").stdout
            raise AssertionError((done.stderr[-1200:] + "\n" + agent).replace(secret, "[key]").replace(code, "[code]"))
        return next(event for event in found if "session" in event)

    try:
        rendered = json.loads(compose("config", "--format", "json").stdout)
        contract = json.loads((ROOT / "infra/sandbox-contract.json").read_text(encoding="utf-8"))
        assert not (problems := validate_rendered_sandbox(rendered, contract, (ROOT / "infra/livekit.yaml").read_text(encoding="utf-8"))), problems
        note("the started Compose file meets the contract")
        compose("build", timeout=600)
        compose("up", "-d")
        deadline = time.monotonic() + 60
        while "healthy" != run("docker", "inspect", "-f", "{{.State.Health.Status}}", f"{PROJECT}-webrtc-1").stdout.strip():
            assert time.monotonic() < deadline, compose("logs", "--tail", "15", "webrtc").stdout
            time.sleep(1)
        note("the WebRTC server starts with its keys and is healthy")

        blocked = lambda name: compose("exec", "-T", name, *(("wget", "-T", "3", "-qO", "/dev/null", "http://1.1.1.1") if name == "webrtc"
                                                             else ("python", "-c", OUT)), ok=None).returncode != 0
        with ThreadPoolExecutor(4) as pool:
            result = dict(zip(contract["services"], pool.map(blocked, contract["services"])))
        assert all(result.values()), result
        note("no service reaches the internet")
        shown = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10))
        assert shown == {"participant": "Atlas (bot)", "disclosure": "true", "urg": "true", "executionAuthorized": "false"}, shown
        note("the page opens on this computer only")

        first = host("first")
        second = compose("run", "--rm", "--no-deps", "-T", "atlas-agent", "agent", ok=(3,)).stdout
        assert events(second)[-1]["outcome"] == "duplicate"
        compose("restart", "-t", "2", "atlas-agent")
        again = host("again")
        assert again["session"] == first["session"] and again["starts"] == "2" and again["consent"] == "ended" and again["agents"] == 1, again
        note("a second agent refuses to start; a restart keeps the session, the ended consent and one agent")

        gap = events(compose("run", "--rm", "--no-deps", "-T", "-e", "ATLAS_ROOM_URL=https://meet.example.com/abc", "atlas-agent", "agent").stdout)[-1]
        assert gap["outcome"] == "no_fit_urg" and gap["gap"], gap
        note("an address without an adapter gives a gap, not an attempt")

        made = compose("exec", "-T", "atlas-agent", "python", "-c", JWT_FIXTURE_COMMAND).stdout.strip()
        assert JWT_SHAPE.fullmatch(made), "the pattern does not find a real token"
        logs = compose("logs", "--no-color").stdout
        asked = [event["received"] for event in events(compose("logs", "--no-color", "--no-log-prefix", "llm-fixture").stdout)]
        assert asked and all(set(json.loads(body)) == {"text"} for body in asked), asked
        leaks = [line for line in logs.splitlines() if secret in line or code in line or JWT_SHAPE.search(line)]
        hidden = JWT_SHAPE.sub("[token]", "\n".join(leaks[:3]).replace(secret, "[key]").replace(code, "[code]"))
        assert not leaks, f"a secret is in the logs:\n{hidden}"
        note("the model gets only text; keys, code and tokens are not in the logs")
    finally:
        compose("down", "-v", "--rmi", "local", "--remove-orphans", "-t", "2", ok=None)
    return passed, time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        passed, seconds = check(Path(folder))
    print(f"{len(passed)} checks in {seconds:.0f} s")
    if args.report:
        REPORT.write_text(json.dumps({
            "schema": "wellmanifest.atlas-agent/sandbox-run/v1", "checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "docker": run("docker", "version", "-f", "{{.Server.Version}}").stdout.strip(), "passed": passed,
            "notChecked": ["a real meeting service", "MFA of a real service", "real microphone, camera or screen", "a real language model"],
            "executionAuthorized": False}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
