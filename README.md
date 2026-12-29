# Valley Transit

**Live site: [valley-transit.vercel.app](https://valley-transit.vercel.app)**

A rider-facing PVTA live vehicle map and a local GTFS-Realtime collection and analysis pipeline. The public site shows a live snapshot. The collector records trip-update delay estimates locally so they can be studied over time.

![Live map of PVTA buses across the Pioneer Valley](docs/live-map.png)

**No reliability score, actual-delay claim, or forecast is shown.** PVTA TripUpdate delay fields are agency-published estimates, not independently observed arrival times. A defensible prediction model needs a validated target and chronological evaluation; this project does not yet have that evidence.

## What it does

- **Live map:** shows every PVTA bus that is reporting its position, refreshed every 30 seconds, with a route filter and a list of active routes.
- **Collector:** polls PVTA's trip-update feed on an interval and stores each stop-level delay estimate, with a timestamp, in a local SQLite database.
- **Analysis:** groups the stored estimates by route, local hour and weekday, and reports the median and 90th percentile for each group.

## Tech stack

Python, FastAPI, SQLite, GTFS-Realtime (protocol buffers), vanilla JavaScript, Leaflet with OpenStreetMap tiles, and Vercel for hosting. Tests use pytest.

## How it works

```
PVTA GTFS-Realtime feeds
   │
   ├── VehiclePosition ──> api/vehicles.py (FastAPI on Vercel)
   │                         parses the protobuf, keeps rider-facing fields,
   │                         edge-caches for 20 s ──> app.js draws the map
   │
   └── TripUpdate ───────> collector.py (runs on your own machine)
                             one row per stop delay estimate ──> data/pvta.sqlite3
                                                                    │
                                                  analyze.py <──────┘
                                                  median and p90 by route, hour, weekday
```

The live API returns only the fields a rider needs (vehicle, position, bearing, route, trip and report time) and drops out-of-range coordinates. If PVTA's feed is down, the API returns a clear 502 and the page shows a retry state instead of breaking.

## Project structure

| Path | What it is |
| --- | --- |
| `index.html`, `styles.css`, `app.js` | The live map page |
| `api/vehicles.py` | FastAPI app: serves the page and the `/api/vehicles` endpoint |
| `collector.py` | Polls trip updates into SQLite |
| `analyze.py` | Summarizes the collected snapshots into `data/summary.json` |
| `tests/` | pytest tests for the parser, the summary and the API |
| `pyproject.toml`, `vercel.json` | Vercel deployment settings |

## Run locally

Requires Python 3.12+ (the collector and analysis also run on 3.10+). Install the dependencies:

```sh
python -m pip install -r requirements-dev.txt
```

Start the live map at http://127.0.0.1:8000:

```sh
uvicorn api.vehicles:app --reload
```

Run the collector after reviewing the data agreement below:

```sh
python collector.py --interval 60
```

It stores timestamped stop-level delay snapshots in `data/pvta.sqlite3`, retries network/feed errors on the next interval, and logs collection outcomes. Use `--once` for a single poll. To summarize collected snapshots:

```sh
python analyze.py
```

The summary groups agency delay estimates by route, local hour and weekday, and reports median and 90th percentile. It is not an actual on-time performance measure. The collector records snapshots only; it does not yet join static GTFS schedule data or infer actual arrival times.

## Tests

```sh
python -m pytest
```

The tests build small GTFS-Realtime feeds in code, so they run offline and never call PVTA.

## Deploy

The static dashboard and `api/vehicles.py` are configured for Vercel. The API fetches PVTA's vehicle-position protobuf, parses it, returns only rider-facing fields, and caches briefly at the edge. The collector is deliberately not part of the Vercel deployment because serverless filesystems are not durable storage. Run it on a machine you control after confirming the current PVTA agreement.

## Data use

PVTA's [real-time data page and usage agreement](https://pvta.com/bus_service/real_time_data.php) limits use to rider assistance or promoting transit, limits copying and redistribution, and may be changed or revoked by PVTA. Review the current agreement before using the collector or deploying the live map. The site displays only the minimum live vehicle fields needed by riders. The SQLite database is local, ignored by Git, and must not be published. If the agreement ends, delete collected PVTA data as required by the agreement. Map tiles come from OpenStreetMap and are attributed in the site.

Transitland currently catalogs the feed and reports successful fetches. This is a third-party health signal; it does not guarantee PVTA uptime. The app handles temporary feed failures.

## Next research milestones

1. Confirm PVTA permission for persistent collection and public live display under the current agreement.
2. Collect enough timestamped observations to describe coverage and data gaps.
3. Download and join the matching static GTFS schedule, after checking its terms. This also lets the map show riders' route names (like B43) instead of PVTA's internal route IDs.
4. Establish a defensible outcome label before calling anything actual delay.
5. Compare a historical median baseline with a model on a chronological holdout; publish MAE only after measuring it.
6. Add weather or academic calendar comparisons only after collecting aligned data.

## Sources

- [PVTA real-time data and usage agreement](https://pvta.com/bus_service/real_time_data.php)
- [PVTA GTFS-Realtime feed catalog record on Transitland](https://www.transit.land/data/feeds/f-drk-pvta~rt)
- [GTFS-Realtime reference](https://gtfs.org/documentation/realtime/reference/)
