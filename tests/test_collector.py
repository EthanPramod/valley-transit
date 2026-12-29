"""Tests for parsing GTFS-Realtime trip updates and storing them."""
import sqlite3

from google.transit import gtfs_realtime_pb2

import collector


def build_feed():
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"

    trip = feed.entity.add(id="1").trip_update
    trip.trip.trip_id = "T1"
    trip.trip.route_id = "B43"
    trip.timestamp = 1_700_000_000
    stop = trip.stop_time_update.add(stop_id="S1", stop_sequence=3)
    stop.arrival.delay = 120
    no_delay = trip.stop_time_update.add(stop_id="S2", stop_sequence=4)
    no_delay.arrival.time = 1_700_000_500  # time only, no delay: should be skipped

    feed.entity.add(id="2").vehicle.vehicle.id = "bus-9"  # not a trip update
    return feed.SerializeToString()


def test_parse_feed_keeps_only_stops_with_delays():
    entities, rows = collector.parse_feed(build_feed(), observed_at=1_700_000_010)
    assert entities == 2
    assert rows == [(1_700_000_010, 1_700_000_000, "T1", "B43", "S1", 3, 120, None)]


def test_rows_fit_the_schema(tmp_path):
    db_path = tmp_path / "data" / "pvta.sqlite3"
    collector.ensure_db(str(db_path))
    _, rows = collector.parse_feed(build_feed(), observed_at=1)
    with sqlite3.connect(db_path) as db:
        db.executemany("INSERT INTO stop_delay_snapshots (observed_at, service_timestamp, trip_id, route_id, "
                       "stop_id, stop_sequence, arrival_delay_seconds, departure_delay_seconds) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        assert db.execute("SELECT COUNT(*) FROM stop_delay_snapshots").fetchone() == (1,)


def test_dropped_connection_is_logged_not_fatal(tmp_path, monkeypatch):
    """A truncated or reset response should skip one poll, not crash the collector."""
    import http.client
    import sys

    def broken(*args, **kwargs):
        raise http.client.IncompleteRead(b"partial")
    monkeypatch.setattr(collector.urllib.request, "urlopen", broken)
    db_path = tmp_path / "pvta.sqlite3"
    monkeypatch.setattr(sys, "argv", ["collector.py", "--once", "--db", str(db_path)])
    collector.main()
    with sqlite3.connect(db_path) as db:
        status, = db.execute("SELECT status FROM collection_runs").fetchone()
    assert "IncompleteRead" in status or "partial" in status
