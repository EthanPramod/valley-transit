"""Short-lived rider-facing proxy for PVTA's public vehicle positions feed."""
import json
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler

from google.transit import gtfs_realtime_pb2

FEED_URL = "https://bustracker.pvta.com/infopoint/GTFS-Realtime.ashx?Type=VehiclePosition"


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._serve()

    def do_OPTIONS(self):
        self._send(204, "")

    def do_POST(self):
        self._send(405, {"error": "Method not allowed"})

    def _serve(self):
        try:
            req = urllib.request.Request(FEED_URL, headers={"User-Agent": "PVTA-Reliability-Tracker/1.0"})
            with urllib.request.urlopen(req, timeout=7) as response:
                payload = response.read(2_000_000)
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(payload)
            vehicles = []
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
                    vehicles.append(item)
            self._send(200, {
                "vehicles": vehicles,
                "fetched_at": int(time.time()),
                "feed_timestamp": feed.header.timestamp if feed.header.HasField("timestamp") else None,
                "source": "PVTA GTFS Realtime",
            }, cache="public, s-maxage=20, stale-while-revalidate=30")
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            self._send(502, {"error": "PVTA live positions are temporarily unavailable", "detail": str(exc)[:180]})
        except Exception:
            self._send(502, {"error": "PVTA live positions could not be read"})

    def _send(self, status, body, cache="no-store"):
        encoded = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        if encoded:
            self.wfile.write(encoded)

