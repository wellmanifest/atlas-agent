"""Invented parts for the live check of compose.yaml: llm | agent | ui | host first | host again."""
import asyncio
import fcntl
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ENV = os.environ
ROOM = ENV.get("ATLAS_ROOM_NAME", "")
AGENT = "agent:atlas"


def say(**fields):
    print(json.dumps(fields), flush=True)


def secrets():
    key, secret = Path(ENV["ATLAS_LIVEKIT_KEYS_FILE"]).read_text().strip().split(": ")
    return key, secret, Path(ENV["ATLAS_ROOM_ACCESS_CODE_FILE"]).read_text().strip()


def proof(code, session):
    return hmac.new(code.encode(), session.encode(), hashlib.sha256).hexdigest()


def serve(port, reply):
    class Handler(BaseHTTPRequestHandler):
        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            status, text = reply(body)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(text.encode())

        do_GET = do_POST = answer

        def log_message(self, *args):
            pass

    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


def llm(body):
    say(role="llm", received=body)
    data = json.loads(body or "{}")
    if set(data) - {"text"}:
        return 422, json.dumps({"error": "only text is accepted"})
    return 200, json.dumps({"text": f"Fixture answer to {len(data.get('text', ''))} characters."})


def page(_body):
    return 200, json.dumps({"participant": "Atlas (bot)", "disclosure": ENV["ATLAS_SHOW_AGENT_DISCLOSURE"],
                            "urg": ENV["ATLAS_SHOW_URG_STATE"], "executionAuthorized": ENV["ATLAS_EXECUTION_AUTHORIZED"]})


async def agent():
    from livekit import api, rtc

    url = ENV["ATLAS_ROOM_URL"]
    if not url.startswith(("ws://", "wss://")):
        say(role="agent", outcome=ENV["ATLAS_UNSUPPORTED_ADAPTER_MODE"], gap="no adapter for this address")
        return 0
    lock = open(ENV["ATLAS_SINGLE_INSTANCE_LOCK"], "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        say(role="agent", outcome="duplicate")
        return 3
    file = Path(ENV["ATLAS_STATE_DIR"]) / "state.json"
    state = json.loads(file.read_text()) if file.exists() else {"session": uuid.uuid4().hex, "starts": 0, "consent": "none"}
    state["starts"] += 1

    def save(**change):
        state.update(change)
        file.with_suffix(".new").write_text(json.dumps(state))
        file.with_suffix(".new").replace(file)
        say(role="agent", **state)

    save()
    key, secret, code = secrets()
    # Without publish rights: the server itself keeps the agent in the lobby until the host lets it in.
    token = (api.AccessToken(key, secret).with_identity(AGENT).with_name("Atlas (bot)").with_kind("agent")
             .with_attributes({"session": state["session"], "starts": str(state["starts"]), "consent": state["consent"],
                               "proof": proof(code, state["session"])})
             .with_grants(api.VideoGrants(room_join=True, room=ROOM, can_publish=False, can_publish_data=False))).to_jwt()
    room, orders = rtc.Room(), asyncio.Queue()
    room.on("data_received", lambda packet: orders.put_nowait(json.loads(packet.data)["order"]) if packet.participant else None)
    while True:
        try:
            await room.connect(url, token)
            break
        except rtc.ConnectError:
            await asyncio.sleep(1)
    task = track = None

    async def picture(source):
        shade = 0
        while True:
            shade = (shade + 16) % 256
            source.capture_frame(rtc.VideoFrame(320, 180, rtc.VideoBufferType.RGBA, bytes([shade, 80, 160, 255]) * (320 * 180)))
            await asyncio.sleep(0.1)

    while True:
        order = await orders.get()
        if order == "admit" and task is None and state["consent"] != "ended":
            source = rtc.VideoSource(320, 180)
            track = await room.local_participant.publish_track(rtc.LocalVideoTrack.create_video_track("synthetic", source))
            task = asyncio.create_task(picture(source))
            body = json.dumps({"text": "The host let Atlas in."}).encode()
            answer = await asyncio.to_thread(lambda: json.load(urllib.request.urlopen(ENV["ATLAS_LLM_ENDPOINT"], body, 10)))
            await room.local_participant.send_text("I am Atlas, a bot. " + answer["text"], topic="chat")
            save(consent="given")
        elif order == "consent_end" and task:
            task.cancel()
            await room.local_participant.unpublish_track(track.sid)
            task = None
            save(consent="ended")


async def host(part):
    from livekit import api, rtc

    key, secret, code = secrets()
    url, started = ENV["ATLAS_ROOM_URL"], time.monotonic()

    async def until(what, test):
        while not test():
            assert time.monotonic() - started < 60, f"not in time: {what}"
            await asyncio.sleep(0.1)

    async def order(name, what, test):
        """Repeat it: a message is lost while the data channel of the agent is not open yet. The agent obeys once."""
        while not test():
            assert time.monotonic() - started < 60, f"not in time: {what}"
            await room.local_participant.publish_data(json.dumps({"order": name}))
            await asyncio.sleep(0.5)

    def passed(name):
        say(role="host", passed=name)

    async with api.LiveKitAPI(url.replace("ws", "http", 1), key, secret) as server:
        if part == "first":
            await server.room.create_room(api.CreateRoomRequest(name=ROOM, empty_timeout=600, departure_timeout=600))  # outlives the restart of the agent
        room, texts, frames = rtc.Room(), [], []

        async def watch(track):
            async for event in rtc.VideoStream(track):
                frames.append((event.frame.width, event.frame.height))

        async def read(reader):
            texts.append(await reader.read_all())

        tasks = []
        room.on("track_subscribed", lambda track, *_: tasks.append(asyncio.create_task(watch(track))))
        room.register_text_stream_handler("chat", lambda reader, _who: tasks.append(asyncio.create_task(read(reader))))
        token = (api.AccessToken(key, secret).with_identity("host").with_grants(api.VideoGrants(room_join=True, room=ROOM))).to_jwt()
        await room.connect(url, token)
        await until("the agent joins", lambda: AGENT in room.remote_participants)
        bot = room.remote_participants[AGENT]
        assert bot.name == "Atlas (bot)" and bot.kind == rtc.ParticipantKind.PARTICIPANT_KIND_AGENT
        passed("the agent is visible and marked as a bot")
        assert hmac.compare_digest(bot.attributes["proof"], proof(code, bot.attributes["session"]))
        passed("the optional code is proved without sending it")
        await room.local_participant.publish_data(json.dumps({"order": "hello"}))
        await asyncio.sleep(2)
        assert not bot.track_publications and not texts and not frames
        listed = (await server.room.list_participants(api.ListParticipantsRequest(room=ROOM))).participants
        assert [p.permission.can_publish for p in listed if p.identity == AGENT] == [False]
        passed("it waits in the lobby and the server gives it no right to publish")
        if part == "again":
            say(role="host", session=bot.attributes["session"], starts=bot.attributes["starts"], consent=bot.attributes["consent"],
                agents=sum(p.identity.startswith("agent:") for p in listed))
            await room.disconnect()
            return 0
        say(role="host", session=bot.attributes["session"])
        await server.room.update_participant(api.UpdateParticipantRequest(room=ROOM, identity=AGENT, permission=api.ParticipantPermission(
            can_subscribe=True, can_publish=True, can_publish_data=True)))
        await order("admit", "a picture and a message", lambda: len(frames) > 5 and texts)
        assert "I am Atlas, a bot" in texts[0] and "Fixture answer" in texts[0]
        passed("after the host lets it in, it sends an invented picture and a text")
        await order("consent_end", "the picture ends", lambda: not bot.track_publications)
        await asyncio.sleep(1)
        count = len(frames)
        await asyncio.sleep(2)
        assert len(frames) == count
        passed("when consent ends, the picture stops")
        await room.disconnect()
    return 0


if __name__ == "__main__":
    role = sys.argv[1]
    if role in ("llm", "ui"):
        serve(8090 if role == "llm" else 8080, llm if role == "llm" else page)
    sys.exit(asyncio.run(agent() if role == "agent" else host(sys.argv[2])))
