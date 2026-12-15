import pytest

from simulate_sos_broadcast import (
    DEFAULT_API_URL,
    DEFAULT_LAT,
    DEFAULT_LON,
    build_sos_payload,
    derive_ws_url,
    generate_responder_fleet,
    parse_args,
)


def test_parse_args_defaults_and_custom_overrides():
    default_args = parse_args([])
    assert default_args.api_url == DEFAULT_API_URL
    assert default_args.ws_url is None
    assert default_args.responders == 3
    assert default_args.radius == 2500.0
    assert default_args.lat == DEFAULT_LAT
    assert default_args.lon == DEFAULT_LON

    custom_args = parse_args(
        [
            "--api-url",
            "https://ctg-shield-backend.onrender.com",
            "--responders",
            "5",
            "--radius",
            "3000",
            "--emergency-type",
            "snatching",
        ]
    )
    assert custom_args.api_url == "https://ctg-shield-backend.onrender.com"
    assert custom_args.responders == 5
    assert custom_args.radius == 3000.0
    assert custom_args.emergency_type == "snatching"


def test_derive_ws_url_converts_http_and_https():
    assert derive_ws_url("http://127.0.0.1:8000/") == "ws://127.0.0.1:8000"
    assert (
        derive_ws_url("https://ctg-shield-backend.onrender.com/")
        == "wss://ctg-shield-backend.onrender.com"
    )
    assert (
        derive_ws_url("https://example.com", ws_url="wss://custom-ws.example.com/")
        == "wss://custom-ws.example.com"
    )


def test_generate_responder_fleet_spatial_distribution_and_guard():
    fleet = generate_responder_fleet(22.3569, 91.8215, count=4)
    assert len(fleet) == 4
    assert [r["user_id"] for r in fleet] == [
        "sim_responder_1",
        "sim_responder_2",
        "sim_responder_3",
        "sim_responder_4",
    ]
    for responder in fleet:
        assert abs(responder["lat"] - 22.3569) < 0.01
        assert abs(responder["lon"] - 91.8215) < 0.01

    with pytest.raises(ValueError):
        generate_responder_fleet(22.3569, 91.8215, count=0)


def test_build_sos_payload_matches_api_schema():
    payload = build_sos_payload(
        lat=22.3375,
        lon=91.8389,
        radius=1800,
        emergency_type="  snatching ",
    )
    assert payload["user_id"] == "sim_victim_001"
    assert payload["latitude"] == 22.3375
    assert payload["longitude"] == 91.8389
    assert payload["broadcast_radius_meters"] == 1800.0
    assert payload["emergency_type"] == "SNATCHING"