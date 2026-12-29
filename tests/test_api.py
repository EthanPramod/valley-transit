"""Tests for the /api/vehicles endpoint, with PVTA's feed replaced by a fake."""
import io
import urllib.error

from fastapi.testclient import TestClient
from google.transit import gtfs_realtime_pb2

from api import vehicles

client = TestClient(vehicles.app)


def fake_feed():
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.timestamp = 1_700_000_000
    bus = feed.entity.add(id="e1").vehicle
    bus.vehicle.id = "bus-7"
    bus.trip.route_id = "B43"
    bus.position.latitude = 42.39
    bus.position.longitude = -72.52
    feed.entity.add(id="e2").vehicle.vehicle.id = "no-position"  # skipped
    bad = feed.entity.add(id="e3").vehicle
    bad.position.latitude = 500  # out of range, skipped
    bad.position.longitude = 0
    return feed.SerializeToString()


def test_vehicles_returns_rider_fields(monkeypatch):
    monkeypatch.setattr(vehicles.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(fake_feed()))
    response = client.get("/api/vehicles")
    assert response.status_code == 200
    body = response.json()
    assert body["feed_timestamp"] == 1_700_000_000
    assert len(body["vehicles"]) == 1
    bus = body["vehicles"][0]
    assert bus["id"] == "bus-7" and bus["route_id"] == "B43" and bus["trip_id"] is None
    assert round(bus["lat"], 2) == 42.39
    assert "s-maxage" in response.headers["cache-control"]


def test_vehicles_reports_feed_outage(monkeypatch):
    def down(*args, **kwargs):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(vehicles.urllib.request, "urlopen", down)
    response = client.get("/api/vehicles")
    assert response.status_code == 502
    assert "temporarily unavailable" in response.json()["error"]


def test_static_pages_are_served():
    assert client.get("/").status_code == 200
    assert client.get("/app.js").headers["content-type"].startswith("text/javascript")
