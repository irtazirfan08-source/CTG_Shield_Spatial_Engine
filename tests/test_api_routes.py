from datetime import datetime, timezone
import time
from unittest.mock import AsyncMock, MagicMock

import asyncpg
from fastapi.testclient import TestClient

from auth_utils import get_current_user
import main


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


def test_root_and_authenticated_profile_route():
    client = TestClient(main.app)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["status"] == "Operational"
    assert root_resp.json()["city"] == "Chittagong, Bangladesh"

    # Unauthenticated request without bearer token must return 401
    unauth_resp = client.get("/api/v1/auth/me")
    assert unauth_resp.status_code == 401

    # Override dependency to verify authenticated user payload
    main.app.dependency_overrides[get_current_user] = lambda: {
        "id": 1,
        "full_name": "Irtaz Irfan",
        "phone_number": "+8801735419295",
        "emergency_contact": "+8801800000000",
    }
    try:
        me_resp = client.get("/api/v1/auth/me")
        assert me_resp.status_code == 200
        body = me_resp.json()
        assert body["status"] == "AUTHENTICATED"
        assert body["user"]["full_name"] == "Irtaz Irfan"
    finally:
        main.app.dependency_overrides.clear()


def test_evaluate_location_route_delegates_to_spatial_service(monkeypatch):
    mocked_assessment = {
        "danger_score": 85,
        "risk_level_tag": "CRITICAL",
        "is_in_active_risk_zone": True,
        "active_zone_details": {"zone_name": "Kotowali Corridor", "thana": "Kotowali"},
        "nearby_incidents_count_30d": 2,
        "coordinates": {"longitude": 91.8389, "latitude": 22.3375},
        "evaluated_hour": 23,
    }
    mock_check = AsyncMock(return_value=mocked_assessment)
    monkeypatch.setattr(main.db_service, "check_user_risk_status", mock_check)

    client = TestClient(main.app)
    resp = client.get(
        "/api/v1/safety/evaluate-location",
        params={"lon": 91.8389, "lat": 22.3375, "simulated_hour": 23},
    )

    assert resp.status_code == 200
    assert resp.json()["danger_score"] == 85
    assert resp.json()["risk_level_tag"] == "CRITICAL"
    mock_check.assert_awaited_once_with(
        longitude=91.8389,
        latitude=22.3375,
        check_hour=23,
    )


def test_report_incident_route_records_spatial_ledger(monkeypatch):
    conn = AsyncMock()
    conn.fetchval = AsyncMock(return_value=509)
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))

    client = TestClient(main.app)
    resp = client.post(
        "/api/v1/incidents/report",
        json={
            "incident_type": "snatching",
            "description": "Mobile snatched near GEC Circle",
            "longitude": 91.8215,
            "latitude": 22.3569,
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "SUCCESS"
    assert data["incident_id"] == 509
    assert conn.fetchval.await_args[0][1] == "SNATCHING"


def test_recent_incidents_route_serializes_postgis_rows(monkeypatch):
    conn = AsyncMock()
    ts = datetime(2026, 12, 8, 4, 0, tzinfo=timezone.utc)
    conn.fetch = AsyncMock(
        return_value=[
            {
                "id": 12,
                "incident_type": "MUGGING",
                "description": "Reported near Agrabad",
                "severity": "high",
                "latitude": 22.3275,
                "longitude": 91.8122,
                "created_at": ts,
            }
        ]
    )
    monkeypatch.setattr(main, "global_pool", _build_mock_pool(conn))

    client = TestClient(main.app)
    resp = client.get("/api/v1/incidents/recent", params={"limit": 10})

    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["id"] == 12
    assert items[0]["latitude"] == 22.3275
    assert items[0]["longitude"] == 91.8122
    assert items[0]["created_at"] == ts.isoformat()


def test_sos_trigger_end_to_end_with_live_websocket_responder(monkeypatch):
    conn = AsyncMock()
    conn.execute = AsyncMock()
    conn.fetchval = AsyncMock(return_value=777)
    mock_pool = _build_mock_pool(conn)

    # Prevent TestClient lifespan from connecting to external PostgreSQL
    monkeypatch.setattr(asyncpg, "create_pool", AsyncMock(return_value=mock_pool))

    try:
        with TestClient(main.app) as client:
            with client.websocket_connect("/ws/safety-stream/responder_42") as ws:
                # Stream responder GPS coordinates ~120m from GEC Circle
                ws.send_json({"lon": 91.8225, "lat": 22.3575})
                for _ in range(20):
                    if "responder_42" in main.sos_dispatcher.user_locations:
                        break
                    time.sleep(0.01)

                sos_resp = client.post(
                    "/api/v1/sos/trigger",
                    json={
                        "user_id": "victim_99",
                        "user_name": "Citizen Victim",
                        "user_phone": "+8801711111111",
                        "emergency_contact": "+8801822222222",
                        "longitude": 91.8215,
                        "latitude": 22.3569,
                        "emergency_type": "MUGGING",
                        "broadcast_radius_meters": 2500.0,
                    },
                )

                assert sos_resp.status_code == 200
                summary = sos_resp.json()
                assert summary["status"] == "SOS_BROADCAST_COMPLETED"
                assert summary["total_responders_alerted"] == 1

                pushed_alarm = ws.receive_json()
                assert pushed_alarm["event"] == "CRITICAL_PROXIMITY_ALARM"
                assert pushed_alarm["siren_trigger"] is True
                assert pushed_alarm["victim"]["id"] == "victim_99"
                assert pushed_alarm["distance_from_victim_meters"] < 500.0

            assert "responder_42" not in main.sos_dispatcher.active_connections
    finally:
        main.sos_dispatcher.active_connections.clear()
        main.sos_dispatcher.user_locations.clear()