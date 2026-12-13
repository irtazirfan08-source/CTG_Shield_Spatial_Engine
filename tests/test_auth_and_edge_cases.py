import asyncio
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from auth_utils import hash_password
import main
from spatial_service import SpatialSafetyService


class _MockAcquire:
    def __init__(self, conn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False


def _build_mock_pool(conn: AsyncMock) -> MagicMock:
    pool = MagicMock()
    pool.acquire.return_value = _MockAcquire(conn)
    pool.close = AsyncMock()
    return pool


def test_health_endpoint_reports_pool_and_ws_telemetry(monkeypatch):
    client = TestClient(main.app)

    monkeypatch.setattr(main, "global_pool", None)
    resp_cold = client.get("/health")
    assert resp_cold.status_code == 200
    cold_data = resp_cold.json()
    assert cold_data["status"] == "healthy"
    assert cold_data["database_pool_ready"] is False
    assert cold_data["active_ws_connections"] == 0

    conn = AsyncMock()
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))
    main.sos_dispatcher.active_connections["responder_test"] = MagicMock()
    try:
        resp_warm = client.get("/health")
        assert resp_warm.status_code == 200
        warm_data = resp_warm.json()
        assert warm_data["database_pool_ready"] is True
        assert warm_data["active_ws_connections"] == 1
    finally:
        main.sos_dispatcher.active_connections.clear()


def test_register_user_success_and_duplicate_phone_rejection(monkeypatch):
    conn = AsyncMock()
    conn.fetchval = AsyncMock(return_value=None)
    conn.fetchrow = AsyncMock(
        return_value={
            "id": 10,
            "full_name": "Irtaz Irfan",
            "phone_number": "+8801700000001",
            "emergency_contact": "+8801800000001",
        }
    )
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))

    client = TestClient(main.app)
    payload = {
        "full_name": "Irtaz Irfan",
        "phone_number": "+8801700000001",
        "emergency_contact": "+8801800000001",
        "password": "StrongPassword2026!",
    }

    created = client.post("/api/v1/auth/register", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "SUCCESS"
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 20
    assert body["user"]["id"] == "10"

    # Simulate existing user lookup returning ID 10
    conn.fetchval = AsyncMock(return_value=10)
    duplicate = client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 400
    assert "already registered" in duplicate.json()["detail"]


def test_login_user_success_and_invalid_credentials(monkeypatch):
    hashed = hash_password("StrongPassword2026!")
    conn = AsyncMock()
    conn.fetchrow = AsyncMock(
        return_value={
            "id": 10,
            "full_name": "Irtaz Irfan",
            "phone_number": "+8801700000001",
            "emergency_contact": "+8801800000001",
            "hashed_password": hashed,
        }
    )
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))

    client = TestClient(main.app)
    ok_resp = client.post(
        "/api/v1/auth/login",
        json={"phone_number": "+8801700000001", "password": "StrongPassword2026!"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["token_type"] == "bearer"
    assert ok_resp.json()["user"]["full_name"] == "Irtaz Irfan"

    bad_resp = client.post(
        "/api/v1/auth/login",
        json={"phone_number": "+8801700000001", "password": "WrongPassword999"},
    )
    assert bad_resp.status_code == 401


def test_oauth2_swagger_token_endpoint(monkeypatch):
    hashed = hash_password("StrongPassword2026!")
    conn = AsyncMock()
    conn.fetchrow = AsyncMock(
        return_value={
            "id": 10,
            "phone_number": "+8801700000001",
            "hashed_password": hashed,
        }
    )
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))

    client = TestClient(main.app)
    resp = client.post(
        "/api/v1/auth/token",
        data={"username": "+8801700000001", "password": "StrongPassword2026!"},
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert len(resp.json()["access_token"]) > 20


def test_database_pool_not_ready_returns_500(monkeypatch):
    monkeypatch.setattr(main, "global_pool", None)
    client = TestClient(main.app)

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"phone_number": "+8801700000001", "password": "StrongPassword2026!"},
    )
    assert login_resp.status_code == 500
    assert login_resp.json()["detail"] == "Database pool not ready."

    incident_resp = client.post(
        "/api/v1/incidents/report",
        json={
            "incident_type": "HAZARD",
            "description": "Blocked road near 2 No Gate",
            "longitude": 91.8229,
            "latitude": 22.3685,
        },
    )
    assert incident_resp.status_code == 500


def test_html_views_map_and_simulator_render():
    client = TestClient(main.app)

    map_resp = client.get("/map")
    assert map_resp.status_code == 200
    assert "text/html" in map_resp.headers["content-type"]
    assert len(map_resp.text) > 100

    sim_resp = client.get("/simulator")
    assert sim_resp.status_code == 200
    assert "text/html" in sim_resp.headers["content-type"]
    assert len(sim_resp.text) > 100


def test_spatial_service_high_and_moderate_zone_tiers():
    async def _run():
        conn = AsyncMock()
        conn.fetchval.return_value = 0

        service = SpatialSafetyService()
        service.pool = _build_mock_pool(conn)

        conn.fetchrow.return_value = {
            "zone_name": "2 No Gate",
            "thana": "Panchlaish",
            "risk_level": "HIGH",
            "dominant_crime_type": "Evening Snatching",
            "peak_start_hour": 20,
            "peak_end_hour": 23,
        }
        high_res = await service.check_user_risk_status(91.8229, 22.3685, check_hour=21)
        assert high_res["danger_score"] == 55
        assert high_res["risk_level_tag"] == "HIGH"

        conn.fetchrow.return_value = {
            "zone_name": "Agrabad Commercial Area",
            "thana": "Double Mooring",
            "risk_level": "MODERATE",
            "dominant_crime_type": "Pickpocketing",
            "peak_start_hour": 17,
            "peak_end_hour": 21,
        }
        mod_res = await service.check_user_risk_status(91.8122, 22.3275, check_hour=18)
        assert mod_res["danger_score"] == 30
        assert mod_res["risk_level_tag"] == "MODERATE"

    asyncio.run(_run())