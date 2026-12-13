# Valley Transit

A rider-facing PVTA live vehicle map and a local GTFS-Realtime collection and analysis pipeline. The public site shows a live snapshot. The collector records trip-update delay estimates locally so they can be studied over time.

**No reliability score, actual-delay claim, or forecast is shown.** PVTA TripUpdate delay fields are agency-published estimates, not independently observed arrival times. A defensible prediction model needs a validated target and chronological evaluation; this project does not yet have that evidence.

## Data use

PVTA's [real-time data page and usage agreement](https://pvta.com/bus_service/real_time_data.php) limits use to rider assistance or promoting transit, limits copying and redistribution, and may be changed or revoked by PVTA. Review the current agreement before using the collector or deploying the live map. The site displays only the minimum live vehicle fields needed by riders. The SQLite database is local, ignored by Git, and must not be published. If the agreement ends, delete collected PVTA data as required by the agreement. Map tiles come from OpenStreetMap and are attributed in the site.

Transitland currently catalogs the feed and reports successful fetches. This is a third-party health signal; it does not guarantee PVTA uptime. The app handles temporary feed failures.

## Run locally

Requires Python 3.10+ and Node.js only for local web serving (or any static server). Install the feed parser dependency:

```sh
python -m pip install -r requirements.txt
```

Run the collector after reviewing the data agreement:

```sh
python collector.py --interval 60
```

It stores timestamped stop-level delay snapshots in `data/pvta.sqlite3`, retries network/feed errors on the next interval, and logs collection outcomes. Use `--once` for a single poll. To summarize collected snapshots:

```sh
python analyze.py
```

The summary groups agency delay estimates by route, local hour and weekday, and reports median and 90th percentile. It is not an actual on-time performance measure. The collector records snapshots only; it does not yet join static GTFS schedule data or infer actual arrival times.

## Deploy

The static dashboard and `api/vehicles.py` are configured for Vercel. The API fetches PVTA's vehicle-position protobuf, parses it, returns only rider-facing fields, and caches briefly at the edge. The collector is deliberately not part of the Vercel deployment because serverless filesystems are not durable storage. Run it on a machine you control after confirming the current PVTA agreement.

## Next research milestones

1. Confirm PVTA permission for persistent collection and public live display under the current agreement.
2. Collect enough timestamped observations to describe coverage and data gaps.
3. Download and join the matching static GTFS schedule, after checking its terms.
4. Establish a defensible outcome label before calling anything actual delay.
5. Compare a historical median baseline with a model on a chronological holdout; publish MAE only after measuring it.
6. Add weather or academic calendar comparisons only after collecting aligned data.

## Sources

- [PVTA real-time data and usage agreement](https://pvta.com/bus_service/real_time_data.php)
- [PVTA GTFS-Realtime feed catalog record on Transitland](https://www.transit.land/data/feeds/f-drk-pvta~rt)
- [GTFS-Realtime reference](https://gtfs.org/documentation/realtime/reference/)
