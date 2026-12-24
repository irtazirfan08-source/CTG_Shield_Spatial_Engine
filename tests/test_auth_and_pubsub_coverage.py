import asyncio
import tomllib
from pathlib import Path

import pytest
from fastapi import HTTPException

import auth_utils
import pubsub

ROOT_DIR = Path(__file__).resolve().parent.parent


class _FakeCursor:
    def __init__(self, row):
        self.row = row
        self.executed = None
        self.closed = False

    def execute(self, query, params=None):
        self.executed = (query, params)

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class _FakeConnection:
    def __init__(self, row):
        self.cur = _FakeCursor(row)
        self.cursor_factory = None
        self.closed = False

    def cursor(self, cursor_factory=None):
        self.cursor_factory = cursor_factory
        return self.cur

    def close(self):
        self.closed = True


class _FakePubSub:
    def __init__(self, started: asyncio.Event):
        self.started = started
        self.subscribed = []
        self.unsubscribed = []
        self.closed = False

    async def subscribe(self, channel: str):
        self.subscribed.append(channel)

    async def unsubscribe(self, channel: str):
        self.unsubscribed.append(channel)

    async def close(self):
        self.closed = True

    async def listen(self):
        self.started.set()
        await asyncio.Event().wait()
        if False:
            yield {}


class _FakeRedis:
    def __init__(self, started: asyncio.Event):
        self.pubsub_instance = _FakePubSub(started)
        self.closed = False

    def pubsub(self):
        return self.pubsub_instance

    async def close(self):
        self.closed = True


def test_get_current_user_returns_user_record(monkeypatch):
    captured = {}
    sample_row = {
        "id": 101,
        "full_name": "Test Responder",
        "phone_number": "+8801711000000",
        "emergency_contact": "+8801722000000",
    }
    fake_conn = _FakeConnection(sample_row)

    def fake_decode(token, key, algorithms):
        captured["token"] = token
        captured["key"] = key
        captured["algorithms"] = algorithms
        return {"sub": "+8801711000000"}

    def fake_connect(dsn):
        captured["dsn"] = dsn
        return fake_conn

    monkeypatch.setattr(auth_utils.jwt, "decode", fake_decode)
    monkeypatch.setattr(auth_utils.psycopg2, "connect", fake_connect)

    result = auth_utils.get_current_user(token="valid.jwt.token")

    assert result == sample_row
    assert captured["token"] == "valid.jwt.token"
    assert captured["key"] == auth_utils.SECRET_KEY
    assert captured["algorithms"] == [auth_utils.ALGORITHM]
    assert captured["dsn"] == auth_utils.DATABASE_URL
    assert fake_conn.cursor_factory is auth_utils.RealDictCursor
    assert fake_conn.cur.executed[1] == ("+8801711000000",)
    assert fake_conn.cur.closed is True
    assert fake_conn.closed is True


def test_get_current_user_raises_401_when_sub_missing(monkeypatch):
    monkeypatch.setattr(auth_utils.jwt, "decode", lambda token, key, algorithms: {})

    with pytest.raises(HTTPException) as exc_info:
        auth_utils.get_current_user(token="token.without.sub")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Could not validate credentials"


def test_get_current_user_raises_401_when_jwt_invalid(monkeypatch):
    def fake_decode(token, key, algorithms):
        raise auth_utils.JWTError("invalid signature")

    monkeypatch.setattr(auth_utils.jwt, "decode", fake_decode)

    with pytest.raises(HTTPException) as exc_info:
        auth_utils.get_current_user(token="bad.jwt.token")

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_get_current_user_raises_401_when_user_not_found(monkeypatch):
    fake_conn = _FakeConnection(None)
    monkeypatch.setattr(
        auth_utils.jwt,
        "decode",
        lambda token, key, algorithms: {"sub": "+8801999999999"},
    )
    monkeypatch.setattr(auth_utils.psycopg2, "connect", lambda dsn: fake_conn)

    with pytest.raises(HTTPException) as exc_info:
        auth_utils.get_current_user(token="missing.user.token")

    assert exc_info.value.status_code == 401
    assert fake_conn.cur.closed is True
    assert fake_conn.closed is True


def test_redis_broadcast_manager_connect_and_disconnect(monkeypatch):
    captured = {}

    async def _run():
        started = asyncio.Event()
        fake_redis = _FakeRedis(started)

        def fake_from_url(url, encoding=None, decode_responses=None):
            captured["url"] = url
            captured["encoding"] = encoding
            captured["decode_responses"] = decode_responses
            return fake_redis

        monkeypatch.setattr(pubsub.aioredis, "from_url", fake_from_url)

        manager = pubsub.RedisBroadcastManager(redis_url="redis://127.0.0.1:6379/2")
        await manager.connect()
        await asyncio.wait_for(started.wait(), timeout=1.0)
        await manager.disconnect()
        await manager._listener_task

        assert captured == {
            "url": "redis://127.0.0.1:6379/2",
            "encoding": "utf-8",
            "decode_responses": True,
        }
        assert fake_redis.pubsub_instance.subscribed == ["sos_dispatch_channel"]
        assert fake_redis.pubsub_instance.unsubscribed == ["sos_dispatch_channel"]
        assert fake_redis.pubsub_instance.closed is True
        assert fake_redis.closed is True
        assert manager._listener_task.done() is True

    asyncio.run(_run())


def test_pyproject_coverage_gate_is_at_least_90_percent():
    raw = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw)
    assert config["tool"]["coverage"]["report"]["fail_under"] >= 90
