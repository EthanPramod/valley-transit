"""Tests for the delay summary."""
import sqlite3

import analyze
import collector


def test_percentile():
    assert analyze.percentile([], 0.9) is None
    assert analyze.percentile([5], 0.9) == 5
    assert analyze.percentile(list(range(1, 11)), 0.9) == 9
    assert analyze.percentile([30, 10, 20], 0.5) == 20


def test_summarize_groups_by_route_hour_and_day(tmp_path):
    db_path = str(tmp_path / "pvta.sqlite3")
    collector.ensure_db(db_path)
    # 2026-12-07 14:00 UTC is a Monday, 9 AM in Amherst (America/New_York).
    monday_9am = 1796652000
    rows = [
        (monday_9am, None, "T1", "B43", "S1", 1, 60, None),
        (monday_9am, None, "T1", "B43", "S2", 2, None, 180),
        (monday_9am, None, "T1", "B43", "S3", 3, 300, None),
    ]
    with sqlite3.connect(db_path) as db:
        db.executemany("INSERT INTO stop_delay_snapshots (observed_at, service_timestamp, trip_id, route_id, "
                       "stop_id, stop_sequence, arrival_delay_seconds, departure_delay_seconds) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    report = analyze.summarize(db_path)
    assert report["snapshot_rows"] == 3
    assert report["routes"] == ["B43"]
    assert report["by_route_hour_day"] == [{
        "route_id": "B43", "hour_local": 9, "day": "Monday",
        "n": 3, "median_seconds": 180, "p90_seconds": 300,
    }]
