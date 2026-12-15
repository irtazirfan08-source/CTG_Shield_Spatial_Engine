import argparse
import asyncio
import json
import math
import httpx


DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_LAT = 22.3569  # GEC Circle, Chattogram
DEFAULT_LON = 91.8215


def derive_ws_url(api_url: str, ws_url: str | None = None) -> str:
    """Convert an HTTP(S) base URL to its matching WS(S) base URL unless overridden."""
    if ws_url:
        return ws_url.rstrip("/")
    clean = api_url.rstrip("/")
    if clean.startswith("https://"):
        return "wss://" + clean[len("https://"):]
    if clean.startswith("http://"):
        return "ws://" + clean[len("http://"):]
    return clean


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate live WebSocket responders and trigger a proximity SOS alert."
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help="Base HTTP URL of the CTG Shield backend (default: http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--ws-url",
        default=None,
        help="Optional explicit WebSocket base URL (derived from --api-url if omitted)",
    )
    parser.add_argument(
        "--responders",
        type=int,
        default=3,
        help="Number of simulated nearby WebSocket responders (default: 3)",
    )
    parser.add_argument(
        "--radius",
        type=float,
        default=2500.0,
        help="SOS broadcast radius in meters (default: 2500.0)",
    )
    parser.add_argument(
        "--lat",
        type=float,
        default=DEFAULT_LAT,
        help="Victim latitude coordinate (default: 22.3569 - GEC Circle)",
    )
    parser.add_argument(
        "--lon",
        type=float,
        default=DEFAULT_LON,
        help="Victim longitude coordinate (default: 91.8215 - GEC Circle)",
    )
    parser.add_argument(
        "--emergency-type",
        default="MUGGING",
        help="Incident category for the simulated SOS alert (default: MUGGING)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Seconds to wait for WebSocket alarm delivery (default: 5.0)",
    )
    return parser.parse_args(argv)


def generate_responder_fleet(center_lat: float, center_lon: float, count: int) -> list[dict]:
    """Deterministically place simulated responders within ~250m-600m of the victim."""
    if count < 1:
        raise ValueError("Responder count must be at least 1.")

    fleet = []
    for idx in range(count):
        angle = (2.0 * math.pi * idx) / count
        offset_deg = 0.002 + (idx % 3) * 0.001  # ~220m to ~440m
        fleet.append(
            {
                "user_id": f"sim_responder_{idx + 1}",
                "lat": round(center_lat + offset_deg * math.sin(angle), 6),
                "lon": round(center_lon + offset_deg * math.cos(angle), 6),
            }
        )
    return fleet


def build_sos_payload(
    lat: float,
    lon: float,
    radius: float,
    emergency_type: str = "MUGGING",
) -> dict:
    """Construct the JSON payload expected by POST /api/v1/sos/trigger."""
    return {
        "user_id": "sim_victim_001",
        "user_name": "Simulated Citizen",
        "user_phone": "+8801700000999",
        "emergency_contact": "+8801800000999",
        "longitude": lon,
        "latitude": lat,
        "emergency_type": emergency_type.strip().upper(),
        "broadcast_radius_meters": float(radius),
    }


async def _listen_responder(
    ws_base: str,
    responder: dict,
    ready_event: asyncio.Event,
    received: list[dict],
    timeout: float,
) -> None:
    import websockets

    uri = f"{ws_base}/ws/safety-stream/{responder['user_id']}"
    async with websockets.connect(uri) as ws:
        await ws.send(json.dumps({"lon": responder["lon"], "lat": responder["lat"]}))
        ready_event.set()
        try:
            raw_msg = await asyncio.wait_for(ws.recv(), timeout=timeout)
            received.append(json.loads(raw_msg))
        except asyncio.TimeoutError:
            pass


async def run_simulation(args: argparse.Namespace) -> dict:
    api_base = args.api_url.rstrip("/")
    ws_base = derive_ws_url(api_base, args.ws_url)
    fleet = generate_responder_fleet(args.lat, args.lon, args.responders)

    ready_events = [asyncio.Event() for _ in fleet]
    received_alarms: list[dict] = []

    listener_tasks = [
        asyncio.create_task(
            _listen_responder(ws_base, responder, ready_events[i], received_alarms, args.timeout)
        )
        for i, responder in enumerate(fleet)
    ]

    await asyncio.gather(*(ev.wait() for ev in ready_events))
    await asyncio.sleep(0.2)

    payload = build_sos_payload(args.lat, args.lon, args.radius, args.emergency_type)
    async with httpx.AsyncClient(timeout=args.timeout) as client:
        response = await client.post(f"{api_base}/api/v1/sos/trigger", json=payload)
        response.raise_for_status()
        trigger_summary = response.json()

    await asyncio.gather(*listener_tasks)
    result = {
        "api_url": api_base,
        "ws_url": ws_base,
        "responders_connected": len(fleet),
        "alarms_received": len(received_alarms),
        "trigger_response": trigger_summary,
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    asyncio.run(run_simulation(parse_args()))