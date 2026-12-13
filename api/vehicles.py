"""PVTA live positions API and static dashboard entry point for Vercel."""
import time
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from google.transit import gtfs_realtime_pb2

ROOT = Path(__file__).resolve().parents[1]
FEED_URL = "https://bustracker.pvta.com/infopoint/GTFS-Realtime.ashx?Type=VehiclePosition"
app = FastAPI(title="Valley Transit")


@app.get("/")
def index():
    return FileResponse(ROOT / "index.html", media_type="text/html")


@app.get("/styles.css")
def styles():
    return FileResponse(ROOT / "styles.css", media_type="text/css")


@app.get("/app.js")
def javascript():
    return FileResponse(ROOT / "app.js", media_type="text/javascript")


@app.get("/api/vehicles")
def vehicles():
    try:
        req = urllib.request.Request(FEED_URL, headers={"User-Agent": "PVTA-Reliability-Tracker/1.0"})
        with urllib.request.urlopen(req, timeout=7) as response:
            payload = response.read(2_000_000)
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(payload)
        result = []
        for entity in feed.entity:
            if not entity.HasField("vehicle") or not entity.vehicle.HasField("position"):
                continue
            vehicle = entity.vehicle
            position = vehicle.position
            item = {
                "id": vehicle.vehicle.id if vehicle.HasField("vehicle") else entity.id,
                "lat": position.latitude,
                "lon": position.longitude,
                "bearing": position.bearing if position.HasField("bearing") else None,
                "speed_mps": position.speed if position.HasField("speed") else None,
                "route_id": vehicle.trip.route_id if vehicle.HasField("trip") and vehicle.trip.HasField("route_id") else None,
                "trip_id": vehicle.trip.trip_id if vehicle.HasField("trip") and vehicle.trip.HasField("trip_id") else None,
                "timestamp": vehicle.timestamp if vehicle.HasField("timestamp") else None,
            }
            if -90 <= item["lat"] <= 90 and -180 <= item["lon"] <= 180:
                result.append(item)
        return JSONResponse(
            {"vehicles": result, "fetched_at": int(time.time()),
             "feed_timestamp": feed.header.timestamp if feed.header.HasField("timestamp") else None,
             "source": "PVTA GTFS Realtime"},
            headers={"Cache-Control": "public, s-maxage=20, stale-while-revalidate=30"},
        )
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return JSONResponse({"error": "PVTA live positions are temporarily unavailable", "detail": str(exc)[:180]}, status_code=502)
    except Exception:
        return JSONResponse({"error": "PVTA live positions could not be read"}, status_code=502)
