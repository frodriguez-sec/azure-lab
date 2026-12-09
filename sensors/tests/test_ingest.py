"""Checks that the ingest service accepts good data, converts units correctly,
rejects bad data and refuses work when its queue is full."""

import time
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from app.shapes import MAX_BATCH_SIZE, drone_observed_at


def aircraft(**changes) -> dict:
    good = {
        "hex": "a1b2c3",
        "flight": "TEST123 ",
        "lat": 40.0,
        "lon": -100.0,
        "alt_baro": 30000,
        "gs": 400.0,
        "track": 90.0,
        "seen": 0.2,
        "seen_pos": 1.0,
        "rssi": -20.1,
    }
    return {**good, **changes}


def document(*entries: dict, now: float = 1_800_000_000.0) -> dict:
    return {"now": now, "messages": 12345, "aircraft": list(entries)}


def drone(uas_id: str = "SIM000000001", **location) -> dict:
    good = {
        "status": 2,
        "direction": 9000,
        "speed_horizontal": 1500,
        "latitude": 400000000,
        "longitude": -1000000000,
        "altitude_geodetic": 60.0,
        "timestamp": 0xFFFF,
    }
    return {
        "basic_id": {"id_type": 1, "ua_type": 2, "uas_id": uas_id},
        "location": {**good, **location},
    }


def wait_until_stored(client: TestClient, count: int) -> dict:
    for _ in range(100):
        stats = client.get("/stats").json()
        if stats["stored"] >= count:
            return stats
        time.sleep(0.01)
    raise AssertionError(f"store never reached {count}: {stats}")


def test_aircraft_is_stored_in_metres_and_metres_per_second():
    with TestClient(create_app(Settings())) as client:
        response = client.post("/aircraft", json=document(aircraft()))
        assert response.status_code == 202
        assert response.json() == {"accepted": 1, "skipped_no_position": 0}
        wait_until_stored(client, 1)
        stored = client.get("/tracks/latest").json()[0]
        assert stored["track_id"] == "a1b2c3"
        assert stored["altitude_m"] == pytest.approx(9144.0)  # 30,000 ft
        assert stored["speed_mps"] == pytest.approx(205.78, abs=0.01)  # 400 kt
        assert stored["heading_deg"] == 90.0
        # Observed one second before the document was written.
        assert datetime.fromisoformat(stored["observed_at"]).timestamp() == 1_799_999_999.0


def test_aircraft_with_no_position_is_skipped_not_rejected():
    no_position = aircraft(hex="d4e5f6", lat=None, lon=None)
    with TestClient(create_app(Settings())) as client:
        response = client.post("/aircraft", json=document(aircraft(), no_position))
        assert response.json() == {"accepted": 1, "skipped_no_position": 1}


def test_aircraft_missing_optional_keys_and_on_the_ground():
    sparse = {"hex": "a1b2c3", "lat": 40.0, "lon": -100.0, "alt_baro": "ground"}
    with TestClient(create_app(Settings())) as client:
        assert client.post("/aircraft", json=document(sparse)).status_code == 202
        wait_until_stored(client, 1)
        stored = client.get("/tracks/latest").json()[0]
        assert stored["altitude_m"] == 0
        assert stored["speed_mps"] is None


def test_newest_report_wins_when_reports_arrive_out_of_order():
    with TestClient(create_app(Settings())) as client:
        client.post("/aircraft", json=document(aircraft(lat=40.5), now=1_800_000_010.0))
        client.post("/aircraft", json=document(aircraft(lat=40.0), now=1_800_000_000.0))
        wait_until_stored(client, 2)
        assert client.get("/tracks/latest").json()[0]["lat"] == 40.5


def test_drone_is_stored_in_degrees_and_metres_per_second():
    with TestClient(create_app(Settings())) as client:
        response = client.post("/drones", json={"reports": [drone()]})
        assert response.status_code == 202
        wait_until_stored(client, 1)
        stored = client.get("/tracks/latest", params={"source": "drone"}).json()[0]
        assert stored["track_id"] == "SIM000000001"
        assert stored["lat"] == 40.0
        assert stored["lon"] == -100.0
        assert stored["speed_mps"] == 15.0
        assert stored["heading_deg"] == 90.0
        assert stored["altitude_m"] == 60.0


def test_drone_unknown_values_become_empty_and_unknown_position_is_skipped():
    unknowns = drone(direction=36100, speed_horizontal=25500, altitude_geodetic=-1000)
    nowhere = drone(uas_id="SIM000000002", latitude=0, longitude=0)
    with TestClient(create_app(Settings())) as client:
        response = client.post("/drones", json={"reports": [unknowns, nowhere]})
        assert response.json() == {"accepted": 1, "skipped_no_position": 1}
        wait_until_stored(client, 1)
        stored = client.get("/tracks/latest").json()[0]
        assert stored["heading_deg"] is None
        assert stored["speed_mps"] is None
        assert stored["altitude_m"] is None


def test_drone_time_past_the_hour_becomes_a_full_time():
    received = datetime(2026, 12, 8, 12, 0, 5, tzinfo=UTC)
    # Five seconds past the hour, received at five past: the same hour.
    assert drone_observed_at(5.0, received) == received
    # 3,598 seconds past the hour, received just after the hour: the hour before.
    assert drone_observed_at(3598.0, received) == datetime(2026, 12, 8, 11, 59, 58, tzinfo=UTC)
    # Unknown: fall back to when it was received.
    assert drone_observed_at(0xFFFF, received) == received


def test_impossible_values_are_rejected():
    with TestClient(create_app(Settings())) as client:
        assert client.post("/aircraft", json=document(aircraft(lat=91))).status_code == 422
        assert client.post("/aircraft", json=document(aircraft(hex="xyz"))).status_code == 422
        too_far = {"reports": [drone(latitude=900_000_001)]}
        assert client.post("/drones", json=too_far).status_code == 422


def test_oversize_and_empty_batches_are_rejected():
    with TestClient(create_app(Settings())) as client:
        too_many = document(*[aircraft()] * (MAX_BATCH_SIZE + 1))
        assert client.post("/aircraft", json=too_many).status_code == 422
        assert client.post("/aircraft", json=document()).status_code == 422
        assert client.post("/drones", json={"reports": []}).status_code == 422


def test_full_queue_refuses_new_work():
    # A store that takes a second per write, and room for one waiting batch.
    slow = Settings(queue_max_batches=1, store_delay_ms=1000)
    with TestClient(create_app(slow)) as client:
        codes = [client.post("/aircraft", json=document(aircraft())).status_code for _ in range(4)]
        assert codes[0] == 202
        assert 503 in codes
        assert client.get("/stats").json()["refused"] >= 1
