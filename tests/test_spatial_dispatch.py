import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from sos_dispatcher import ProximitySOSDispatcher
from spatial_service import SpatialSafetyService


class _MockPoolAcquire:
    def __init__(self, conn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False


def _build_mocked_spatial_service(conn) -> SpatialSafetyService:
    service = SpatialSafetyService()
    mock_pool = MagicMock()
    mock_pool.acquire.return_value = _MockPoolAcquire(conn)
    service.pool = mock_pool
    return service


def test_spatial_risk_scoring_critical_zone_and_incident_cap():
    async def _run():
        conn = AsyncMock()
        conn.fetchrow.return_value = {
            "zone_name": "Kotowali Late-Night Corridor",
            "thana": "Kotowali",
            "risk_level": "CRITICAL",
            "dominant_crime_type": "SNATCHING",
            "peak_start_hour": 22,
            "peak_end_hour": 4,
        }
        # 4 incidents * 10 = 40, capped at +25 -> 10 (base) + 65 (CRITICAL) + 25 = 100
        conn.fetchval.return_value = 4

        service = _build_mocked_spatial_service(conn)
        result = await service.check_user_risk_status(
            longitude=91.8389,
            latitude=22.3375,
            check_hour=23,
        )

        assert result["danger_score"] == 100
        assert result["risk_level_tag"] == "CRITICAL"
        assert result["is_in_active_risk_zone"] is True
        assert result["active_zone_details"]["thana"] == "Kotowali"
        assert result["nearby_incidents_count_30d"] == 4
        assert result["evaluated_hour"] == 23

    asyncio.run(_run())


def test_spatial_risk_scoring_low_and_moderate_thresholds():
    async def _run():
        conn = AsyncMock()
        conn.fetchrow.return_value = None
        conn.fetchval.return_value = 0

        service = _build_mocked_spatial_service(conn)
        low_res = await service.check_user_risk_status(91.8212, 22.3590, check_hour=11)
        assert low_res["danger_score"] == 10
        assert low_res["risk_level_tag"] == "LOW"
        assert low_res["is_in_active_risk_zone"] is False
        assert low_res["active_zone_details"] is None

        # 2 nearby incidents outside risk polygon -> 10 + 20 = 30 (MODERATE)
        conn.fetchval.return_value = 2
        mod_res = await service.check_user_risk_status(91.8212, 22.3590, check_hour=14)
        assert mod_res["danger_score"] == 30
        assert mod_res["risk_level_tag"] == "MODERATE"

    asyncio.run(_run())


def test_spatial_log_and_nearby_incidents_serialization():
    async def _run():
        conn = AsyncMock()
        conn.fetchval.return_value = 42
        occurred = datetime(2026, 12, 6, 5, 15, tzinfo=timezone.utc)
        conn.fetch.return_value = [
            {
                "id": 101,
                "incident_type": "ROBBERY",
                "description": "Reported near station road",
                "occurred_at": occurred,
                "distance_meters": 320.0,
            }
        ]

        service = _build_mocked_spatial_service(conn)
        new_id = await service.log_incident(
            incident_type="ROBBERY",
            description="Reported near station road",
            longitude=91.8389,
            latitude=22.3375,
            reporter_id="citizen_77",
        )
        assert new_id == "42"

        nearby = await service.get_nearby_incidents(91.8389, 22.3375, radius_meters=1500)
        assert len(nearby) == 1
        assert nearby[0]["id"] == "101"
        assert nearby[0]["occurred_at"] == occurred.isoformat()
        assert nearby[0]["distance_meters"] == 320.0

    asyncio.run(_run())


def test_haversine_distance_chittagong_landmarks():
    # Identical coordinates -> 0 meters
    zero_dist = ProximitySOSDispatcher.calculate_haversine_distance(
        91.8212, 22.3590, 91.8212, 22.3590
    )
    assert zero_dist == 0.0

    # GEC Circle (91.8212, 22.3590) to Kotowali Thana (91.8389, 22.3375) ~ 3.0 km
    gec_to_kotowali = ProximitySOSDispatcher.calculate_haversine_distance(
        91.8212, 22.3590, 91.8389, 22.3375
    )
    assert 2800.0 <= gec_to_kotowali <= 3200.0


def test_sos_dispatcher_proximity_filtering_and_victim_exclusion():
    async def _run():
        dispatcher = ProximitySOSDispatcher()

        ws_victim = AsyncMock()
        ws_near = AsyncMock()
        ws_far = AsyncMock()
        ws_broken = AsyncMock()
        ws_broken.send_json.side_effect = RuntimeError("Socket closed abruptly")

        await dispatcher.connect("victim_1", ws_victim)
        await dispatcher.connect("resp_near", ws_near)
        await dispatcher.connect("resp_far", ws_far)
        await dispatcher.connect("resp_broken", ws_broken)

        # Victim at GEC Circle
        dispatcher.update_location("victim_1", longitude=91.8212, latitude=22.3590)
        # Near responder ~350m away (inside 2000m radius)
        dispatcher.update_location("resp_near", longitude=91.8240, latitude=22.3610)
        # Far responder at Kotowali ~3.0 km away (outside 2000m radius)
        dispatcher.update_location("resp_far", longitude=91.8389, latitude=22.3375)
        # Broken socket responder ~250m away (inside 2000m radius)
        dispatcher.update_location("resp_broken", longitude=91.8225, latitude=22.3605)

        report = await dispatcher.broadcast_emergency_alarm(
            victim_user_id="victim_1",
            victim_name="Citizen A",
            victim_phone="+8801700000000",
            longitude=91.8212,
            latitude=22.3590,
            emergency_type="SNATCHING_ALERT",
            radius_meters=2000.0,
        )

        assert report["status"] == "SOS_BROADCAST_COMPLETED"
        assert report["total_responders_alerted"] == 2

        statuses = {r["user_id"]: r["delivery_status"] for r in report["alerted_responders"]}
        assert statuses == {"resp_near": "DELIVERED", "resp_broken": "FAILED"}

        # Victim and out-of-radius responder must never receive SOS push
        ws_victim.send_json.assert_not_awaited()
        ws_far.send_json.assert_not_awaited()

        # Near responder receives personalized payload with distance & siren trigger
        ws_near.send_json.assert_awaited_once()
        sent_payload = ws_near.send_json.call_args[0][0]
        assert sent_payload["event"] == "CRITICAL_PROXIMITY_ALARM"
        assert sent_payload["siren_trigger"] is True
        assert sent_payload["victim"]["id"] == "victim_1"
        assert "22.359,91.8212" in sent_payload["location"]["google_maps_link"]
        assert 0.0 < sent_payload["distance_from_victim_meters"] <= 2000.0

    asyncio.run(_run())


def test_sos_dispatcher_disconnect_cleans_up_state():
    async def _run():
        dispatcher = ProximitySOSDispatcher()
        ws = AsyncMock()

        await dispatcher.connect("responder_9", ws)
        dispatcher.update_location("responder_9", longitude=91.8300, latitude=22.3500)
        assert "responder_9" in dispatcher.active_connections
        assert "responder_9" in dispatcher.user_locations

        dispatcher.disconnect("responder_9")
        assert "responder_9" not in dispatcher.active_connections
        assert "responder_9" not in dispatcher.user_locations

    asyncio.run(_run())