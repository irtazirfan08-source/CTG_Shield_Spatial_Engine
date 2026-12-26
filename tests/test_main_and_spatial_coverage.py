import asyncio
import tomllib
from datetime import datetime as real_datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import OAuth2PasswordRequestForm

import main
import spatial_service

ROOT_DIR = Path(__file__).resolve().parent.parent


class _FixedDateTime:
    @classmethod
    def now(cls):
        return real_datetime(2026, 12, 26, 14, 0, 0)


class _FakeAcquireCtx:
    def __init__(self, conn=None, error=None):
        self.conn = conn
        self.error = error

    async def __aenter__(self):
        if self.error is not None:
            raise self.error
        return self.conn

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(self, fetchrow_result=None, fetch_result=None, fetchval_result=0):
        self.fetchrow_result = fetchrow_result
        self.fetch_result = [] if fetch_result is None else fetch_result
        self.fetchval_result = fetchval_result

    async def fetchrow(self, *args, **kwargs):
        return self.fetchrow_result

    async def fetch(self, *args, **kwargs):
        return self.fetch_result

    async def fetchval(self, *args, **kwargs):
        return self.fetchval_result

    async def execute(self, *args, **kwargs):
        return "OK"


class _FakePool:
    def __init__(self, conn=None, error=None):
        self.conn = conn if conn is not None else _FakeConn()
        self.error = error

    def acquire(self):
        return _FakeAcquireCtx(conn=self.conn, error=self.error)


def test_spatial_check_user_risk_status_defaults_check_hour(monkeypatch):
    monkeypatch.setattr(spatial_service, "datetime", _FixedDateTime)
    monkeypatch.setattr(main.db_service, "pool", _FakePool(_FakeConn()))

    result = asyncio.run(
        main.db_service.check_user_risk_status(longitude=91.8229, latitude=22.3685)
    )

    assert "danger_score" in result
    assert isinstance(result["danger_score"], (int, float))
    assert "risk_level_tag" in result


def test_run_db_migrations_noop_when_pool_missing(monkeypatch):
    monkeypatch.setattr(main, "global_pool", None)
    assert asyncio.run(main.run_db_migrations()) is None


def test_init_db_endpoint_returns_success_without_pool(monkeypatch):
    monkeypatch.setattr(main, "global_pool", None)
    result = asyncio.run(main.initialize_database())
    assert result == {
        "status": "success",
        "message": "Database schema updated successfully!",
    }


def test_auth_endpoints_return_500_when_pool_missing(monkeypatch):
    monkeypatch.setattr(main, "global_pool", None)

    with pytest.raises(HTTPException) as reg_exc:
        asyncio.run(main.register_user(None))
    assert reg_exc.value.status_code == 500
    assert reg_exc.value.detail == "Database pool not ready."

    with pytest.raises(HTTPException) as tok_exc:
        asyncio.run(main.swagger_token_login(None))
    assert tok_exc.value.status_code == 500
    assert tok_exc.value.detail == "Database pool not ready."


def test_swagger_token_login_raises_401_for_unknown_user(monkeypatch):
    monkeypatch.setattr(main, "global_pool", _FakePool(_FakeConn(fetchrow_result=None)))
    form = OAuth2PasswordRequestForm(username="+8801700000000", password="wrong")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.swagger_token_login(form))

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Incorrect phone number or password"


def test_incident_and_sos_endpoints_return_500_when_pool_missing(monkeypatch):
    monkeypatch.setattr(main, "global_pool", None)

    with pytest.raises(HTTPException) as inc_exc:
        asyncio.run(main.get_recent_incidents(limit=10))
    assert inc_exc.value.status_code == 500
    assert inc_exc.value.detail == "Database pool not ready."

    with pytest.raises(HTTPException) as sos_exc:
        asyncio.run(main.trigger_emergency_sos(None))
    assert sos_exc.value.status_code == 500
    assert sos_exc.value.detail == "Database pool not ready."


def test_endpoints_surface_database_and_service_errors_as_500(monkeypatch):
    dummy_incident = SimpleNamespace(
        incident_type="SNATCHING",
        description="test",
        latitude=22.3569,
        longitude=91.7832,
        severity="high",
        reporter_id=1,
    )
    dummy_sos = SimpleNamespace(
        description="help",
        longitude=91.7832,
        latitude=22.3569,
        emergency_type="SNATCHING",
        broadcast_radius_meters=1000.0,
        reporter_id=1,
    )

    monkeypatch.setattr(main, "global_pool", _FakePool(error=RuntimeError("db down")))
    with pytest.raises(HTTPException) as recent_exc:
        asyncio.run(main.get_recent_incidents(limit=5))
    assert recent_exc.value.status_code == 500
    assert "Database query error: db down" in recent_exc.value.detail

    async def fail_eval(*args, **kwargs):
        raise RuntimeError("spatial boom")

    monkeypatch.setattr(main.db_service, "check_user_risk_status", fail_eval)
    with pytest.raises(HTTPException) as eval_exc:
        asyncio.run(
            main.evaluate_user_location(lon=91.8229, lat=22.3685, simulated_hour=12)
        )
    assert eval_exc.value.status_code == 500
    assert eval_exc.value.detail == "spatial boom"

    monkeypatch.setattr(
        main, "global_pool", _FakePool(error=RuntimeError("insert failed"))
    )
    with pytest.raises(HTTPException) as report_exc:
        asyncio.run(main.report_incident(dummy_incident))
    assert report_exc.value.status_code == 500
    assert report_exc.value.detail == "insert failed"

    monkeypatch.setattr(
        main, "global_pool", _FakePool(error=RuntimeError("sos db failed"))
    )
    with pytest.raises(HTTPException) as sos_exc:
        asyncio.run(main.trigger_emergency_sos(dummy_sos))
    assert sos_exc.value.status_code == 500
    assert sos_exc.value.detail == "sos db failed"


def test_pyproject_coverage_gate_is_at_least_95_percent():
    raw = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw)
    assert config["tool"]["coverage"]["report"]["fail_under"] >= 95
