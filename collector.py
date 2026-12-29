"""Poll PVTA GTFS-Realtime trip updates into a local SQLite database.

Run only after reviewing PVTA's current data usage agreement. This collector
keeps observations locally and does not upload or publish the database.
"""
import argparse
import http.client
import logging
import os
import sqlite3
import time
import urllib.request

from google.transit import gtfs_realtime_pb2
from google.protobuf.message import DecodeError

TRIP_UPDATES_URL = "https://bustracker.pvta.com/infopoint/GTFS-Realtime.ashx?Type=TripUpdate"
SCHEMA = """
CREATE TABLE IF NOT EXISTS stop_delay_snapshots (
  id INTEGER PRIMARY KEY,
  observed_at INTEGER NOT NULL,
  service_timestamp INTEGER,
  trip_id TEXT,
  route_id TEXT,
  stop_id TEXT,
  stop_sequence INTEGER,
  arrival_delay_seconds INTEGER,
  departure_delay_seconds INTEGER
);
CREATE INDEX IF NOT EXISTS snapshots_observed ON stop_delay_snapshots(observed_at);
CREATE INDEX IF NOT EXISTS snapshots_route ON stop_delay_snapshots(route_id);
CREATE UNIQUE INDEX IF NOT EXISTS snapshots_unique ON stop_delay_snapshots
 (observed_at, trip_id, stop_id, stop_sequence);
CREATE TABLE IF NOT EXISTS collection_runs (
  observed_at INTEGER PRIMARY KEY,
  received_entities INTEGER NOT NULL,
  stored_snapshots INTEGER NOT NULL,
  status TEXT NOT NULL
);
"""


def ensure_db(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)


def parse_feed(payload, observed_at):
    """Return one row per stop update with an explicitly supplied delay."""
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(payload)
    rows = []
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        update = entity.trip_update
        trip_id = update.trip.trip_id or None
        route_id = update.trip.route_id or None
        service_timestamp = update.timestamp if update.HasField("timestamp") else None
        for stop in update.stop_time_update:
            arrival = stop.arrival.delay if stop.HasField("arrival") and stop.arrival.HasField("delay") else None
            departure = stop.departure.delay if stop.HasField("departure") and stop.departure.HasField("delay") else None
            if arrival is None and departure is None:
                continue
            rows.append((observed_at, service_timestamp, trip_id, route_id,
                         stop.stop_id or None,
                         stop.stop_sequence if stop.HasField("stop_sequence") else None,
                         arrival, departure))
    return len(feed.entity), rows


def collect_once(db_path, timeout=20):
    observed_at = int(time.time())
    request = urllib.request.Request(TRIP_UPDATES_URL, headers={"User-Agent": "PVTA-Reliability-Tracker/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read(8_000_000)
    entities, rows = parse_feed(payload, observed_at)
    with sqlite3.connect(db_path) as db:
        db.executemany("""INSERT OR IGNORE INTO stop_delay_snapshots
          (observed_at, service_timestamp, trip_id, route_id, stop_id, stop_sequence,
           arrival_delay_seconds, departure_delay_seconds)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", rows)
        db.execute("INSERT OR REPLACE INTO collection_runs VALUES (?, ?, ?, ?)",
                   (observed_at, entities, len(rows), "ok"))
    return entities, len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/pvta.sqlite3", help="Local SQLite path (default: data/pvta.sqlite3)")
    parser.add_argument("--interval", type=int, default=60, help="Polling interval in seconds")
    parser.add_argument("--once", action="store_true", help="Collect one snapshot and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ensure_db(args.db)
    while True:
        started = time.monotonic()
        try:
            entities, count = collect_once(args.db)
            logging.info("Feed entities: %d; stop delay snapshots stored: %d", entities, count)
        # OSError covers URLError, timeouts and dropped connections; HTTPException covers
        # truncated responses. Any of these should skip one poll, not stop the collector.
        except (OSError, http.client.HTTPException, ValueError, DecodeError, sqlite3.Error) as exc:
            logging.warning("Collection failed; next attempt will retry: %s", exc)
            try:
                with sqlite3.connect(args.db) as db:
                    db.execute("INSERT OR REPLACE INTO collection_runs VALUES (?, 0, 0, ?)",
                               (int(time.time()), str(exc)[:300]))
            except sqlite3.Error as db_exc:
                logging.warning("Could not record the failed run: %s", db_exc)
        if args.once:
            break
        time.sleep(max(1, args.interval - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
