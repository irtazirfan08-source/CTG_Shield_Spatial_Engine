import asyncio
import json
import tomllib
from pathlib import Path

import websockets

import simulate_sos_broadcast as sim

ROOT_DIR = Path(__file__).resolve().parent.parent


class _FakeWebSocket:
    def __init__(self, uri: str, reply: dict | None = None, timeout: bool = False):
        self.uri = uri
        self.reply = reply
        self.timeout = timeout
        self.sent: list[dict] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def send(self, message: str):
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        if self.timeout:
            raise asyncio.TimeoutError()
        return json.dumps(self.reply or {"event": "SOS_ALARM"})


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload
        self.status_checked = False

    def raise_for_status(self):
        self.status_checked = True

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, captured: dict, response_payload: dict):
        self.captured = captured
        self.response_payload = response_payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url: str, json: dict):
        self.captured["url"] = url
        self.captured["json"] = json
        return _FakeResponse(self.response_payload)


def test_derive_ws_url_passthrough_for_non_http_scheme():
    assert sim.derive_ws_url("ws://localhost:8000/") == "ws://localhost:8000"
    assert sim.derive_ws_url("wss://example.com/") == "wss://example.com"


def test_listen_responder_receives_alarm_and_sets_ready(monkeypatch):
    created: list[_FakeWebSocket] = []

    def fake_connect(uri: str):
        ws = _FakeWebSocket(uri, reply={"event": "SOS_ALERT", "alert_id": 42})
        created.append(ws)
        return ws

    monkeypatch.setattr(websockets, "connect", fake_connect)

    async def _run():
        ready = asyncio.Event()
        received: list[dict] = []
        await sim._listen_responder(
            "ws://127.0.0.1:8000",
            {"user_id": "sim_responder_1", "lat": 22.357, "lon": 91.822},
            ready,
            received,
            timeout=1.0,
        )
        assert ready.is_set()
        assert len(created) == 1
        assert created[0].uri == "ws://127.0.0.1:8000/ws/safety-stream/sim_responder_1"
        assert created[0].sent == [{"lon": 91.822, "lat": 22.357}]
        assert received == [{"event": "SOS_ALERT", "alert_id": 42}]

    asyncio.run(_run())


def test_listen_responder_ignores_timeout(monkeypatch):
    def fake_connect(uri: str):
        return _FakeWebSocket(uri, timeout=True)

    monkeypatch.setattr(websockets, "connect", fake_connect)

    async def _run():
        ready = asyncio.Event()
        received: list[dict] = []
        await sim._listen_responder(
            "ws://127.0.0.1:8000",
            {"user_id": "sim_responder_timeout", "lat": 22.357, "lon": 91.822},
            ready,
            received,
            timeout=0.5,
        )
        assert ready.is_set()
        assert received == []

    asyncio.run(_run())


def test_run_simulation_connects_fleet_and_posts_sos(monkeypatch, capsys):
    ws_uris: list[str] = []
    captured_post: dict = {}

    def fake_connect(uri: str):
        ws_uris.append(uri)
        return _FakeWebSocket(uri, reply={"event": "SOS_ALERT", "uri": uri})

    def fake_client_factory(*args, **kwargs):
        return _FakeAsyncClient(
            captured_post,
            {"status": "dispatched", "notified_responders": 2},
        )

    monkeypatch.setattr(websockets, "connect", fake_connect)
    monkeypatch.setattr(sim.httpx, "AsyncClient", fake_client_factory)

    args = sim.parse_args(
        [
            "--api-url",
            "http://127.0.0.1:8000/",
            "--responders",
            "2",
            "--radius",
            "1500",
            "--emergency-type",
            "snatching",
            "--timeout",
            "1.0",
        ]
    )
    result = asyncio.run(sim.run_simulation(args))

    assert result["api_url"] == "http://127.0.0.1:8000"
    assert result["ws_url"] == "ws://127.0.0.1:8000"
    assert result["responders_connected"] == 2
    assert result["alarms_received"] == 2
    assert result["trigger_response"] == {
        "status": "dispatched",
        "notified_responders": 2,
    }
    assert len(ws_uris) == 2
    assert captured_post["url"] == "http://127.0.0.1:8000/api/v1/sos/trigger"
    assert captured_post["json"]["broadcast_radius_meters"] == 1500.0
    assert captured_post["json"]["emergency_type"] == "SNATCHING"

    stdout_data = json.loads(capsys.readouterr().out)
    assert stdout_data["alarms_received"] == 2


def test_pyproject_coverage_gate_is_at_least_80_percent():
    raw = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw)
    assert config["tool"]["coverage"]["report"]["fail_under"] >= 80
