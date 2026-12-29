"""Summarize collected PVTA delay snapshots; these are agency estimates, not actual arrivals."""
import argparse
import json
import os
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from statistics import median
from zoneinfo import ZoneInfo


def percentile(values, fraction):
    values = sorted(values)
    if not values:
        return None
    index = round((len(values) - 1) * fraction)
    return values[index]


def summarize(db_path):
    db = sqlite3.connect(db_path)
    rows = db.execute("""SELECT observed_at, route_id,
      COALESCE(arrival_delay_seconds, departure_delay_seconds)
      FROM stop_delay_snapshots
      WHERE COALESCE(arrival_delay_seconds, departure_delay_seconds) IS NOT NULL""").fetchall()
    db.close()
    groups = defaultdict(list)
    tz = ZoneInfo("America/New_York")
    for observed, route, delay in rows:
        local = datetime.fromtimestamp(observed, tz)
        groups[(route or "unknown", local.hour, local.strftime("%A"))].append(delay)
    report = {
        "scope": "Agency-published GTFS-Realtime delay estimates at collection time; not observed actual arrival delays.",
        "snapshot_rows": len(rows),
        "routes": sorted({route for route, _, _ in groups}),
        "by_route_hour_day": [
            {"route_id": route, "hour_local": hour, "day": day,
             "n": len(values), "median_seconds": median(values),
             "p90_seconds": percentile(values, .90)}
            for (route, hour, day), values in sorted(groups.items())
        ],
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/pvta.sqlite3")
    parser.add_argument("--out", default="data/summary.json")
    args = parser.parse_args()
    # sqlite3.connect() would silently create an empty file, so check first.
    if not os.path.exists(args.db):
        sys.exit(f"No database at {args.db}. Run collector.py first.")
    report = summarize(args.db)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps({"snapshot_rows": report["snapshot_rows"], "routes": report["routes"], "output": args.out}, indent=2))


if __name__ == "__main__":
    main()
