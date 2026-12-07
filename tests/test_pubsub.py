import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

from pubsub import RedisBroadcastManager


def test_publish_sos_serializes_payload_to_dispatch_channel():
    async def _run():
        manager = RedisBroadcastManager(redis_url="redis://fake-url")
        mock_redis = MagicMock()
        mock_redis.publish = AsyncMock()
        manager.redis = mock_redis

        test_payload = {
            "incident_id": "INC-708",
            "lat": 22.3569,
            "lng": 91.7832,
            "severity": "CRITICAL",
        }

        await manager.publish_sos(test_payload)

        mock_redis.publish.assert_awaited_once()
        channel_arg, message_arg = mock_redis.publish.call_args[0]
        assert channel_arg == "sos_dispatch_channel"
        assert json.loads(message_arg) == test_payload

    asyncio.run(_run())


def test_listen_loop_dispatches_to_sync_and_async_handlers():
    async def _run():
        manager = RedisBroadcastManager(redis_url="redis://fake-url")

        incoming_event = {
            "incident_id": "INC-902",
            "lat": 22.3375,
            "lng": 91.8389,
            "severity": "HIGH",
        }

        async def _fake_listen():
            yield {"type": "subscribe", "data": 1}
            yield {"type": "message", "data": json.dumps(incoming_event)}

        mock_pubsub = MagicMock()
        mock_pubsub.listen = _fake_listen
        manager.pubsub = mock_pubsub

        sync_received = []
        async_received = []

        def on_sync_alert(data: dict):
            sync_received.append(data)

        async def on_async_alert(data: dict):
            async_received.append(data)

        manager.register_handler(on_sync_alert)
        manager.register_handler(on_async_alert)

        await manager._listen_loop()

        assert sync_received == [incoming_event]
        assert async_received == [incoming_event]

        manager.unregister_handler(on_sync_alert)
        assert on_sync_alert not in manager.listeners
        assert on_async_alert in manager.listeners

    asyncio.run(_run())


def test_disconnect_unsubscribes_and_closes_redis_resources():
    async def _run():
        manager = RedisBroadcastManager(redis_url="redis://fake-url")
        mock_redis = MagicMock()
        mock_redis.close = AsyncMock()
        mock_pubsub = MagicMock()
        mock_pubsub.unsubscribe = AsyncMock()
        mock_pubsub.close = AsyncMock()

        manager.redis = mock_redis
        manager.pubsub = mock_pubsub

        await manager.disconnect()

        mock_pubsub.unsubscribe.assert_awaited_once_with("sos_dispatch_channel")
        mock_pubsub.close.assert_awaited_once()
        mock_redis.close.assert_awaited_once()

    asyncio.run(_run())