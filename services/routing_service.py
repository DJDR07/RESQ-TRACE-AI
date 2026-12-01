"""Configurable OSRM routing service for RESQ-TRACE AI."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from services.location_service import LocationValidationError, validate_coordinates

ROUTE_SAFETY_WARNING = (
    "WARNING: Shortest or fastest OSRM routes use standard OpenStreetMap road geometry only "
    "and are NOT verified safe disaster-response routes. Responders must verify road conditions, "
    "floodwater depth, downed power lines, and obstructions on the ground."
)


class RoutingServiceError(Exception):
    """Raised when route validation or upstream OSRM lookup fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def calculate_osrm_route(
    origin_lat: Any,
    origin_lon: Any,
    dest_lat: Any,
    dest_lon: Any,
    osrm_base_url: str,
    timeout_seconds: float = 6.0,
    blocked_road_reports: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Query a configurable OSRM server and attach disaster-safety warnings."""
    try:
        o_lat, o_lon = validate_coordinates(origin_lat, origin_lon)
        d_lat, d_lon = validate_coordinates(dest_lat, dest_lon)
    except LocationValidationError as exc:
        raise RoutingServiceError(exc.message, status_code=400) from exc

    if o_lat == d_lat and o_lon == d_lon:
        raise RoutingServiceError(
            "Origin and destination coordinates must be different.",
            status_code=400,
        )

    base = (osrm_base_url or "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise RoutingServiceError("Routing provider URL is not validly configured.", status_code=500)

    route_url = (
        f"{base}/route/v1/driving/"
        f"{o_lon},{o_lat};{d_lon},{d_lat}"
        "?overview=full&geometries=geojson"
    )
    req = urllib.request.Request(
        route_url,
        headers={"User-Agent": "RESQ-TRACE-AI/0.1 (Odisha Disaster Pilot)"},
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                raise RoutingServiceError(
                    "Routing service returned a non-OK HTTP status.",
                    status_code=502,
                )
            raw_body = resp.read(2 * 1024 * 1024).decode("utf-8", errors="replace")
    except RoutingServiceError:
        raise
    except urllib.error.HTTPError as exc:
        raise RoutingServiceError(
            f"Routing provider returned HTTP {exc.code}.",
            status_code=502,
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RoutingServiceError(
            "Routing service is currently unreachable or timed out.",
            status_code=503,
        ) from exc

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise RoutingServiceError(
            "Routing service returned invalid JSON response.",
            status_code=502,
        ) from exc

    if not isinstance(data, dict) or data.get("code") != "Ok" or not data.get("routes"):
        raise RoutingServiceError(
            "No drivable road route was found between the selected coordinates.",
            status_code=404,
        )

    primary = data["routes"][0]
    distance_m = float(primary.get("distance", 0.0))
    duration_s = float(primary.get("duration", 0.0))
    geometry = primary.get("geometry")

    hazards = blocked_road_reports or []
    unverified_hazards = [
        h for h in hazards if h.get("verification_status") in {"unverified", "simulated_demonstration"}
    ]

    return {
        "provider": base,
        "origin": {"lat": o_lat, "lon": o_lon},
        "destination": {"lat": d_lat, "lon": d_lon},
        "distance_meters": round(distance_m, 1),
        "distance_km": round(distance_m / 1000.0, 2),
        "duration_seconds": round(duration_s, 1),
        "duration_minutes": round(duration_s / 60.0, 1),
        "geometry": geometry,
        "verified_safe_route": False,
        "safety_warning": ROUTE_SAFETY_WARNING,
        "reported_road_hazards_count": len(hazards),
        "unverified_road_hazards_count": len(unverified_hazards),
        "reported_road_hazards": [
            {
                "id": h["id"],
                "title": h["title"],
                "source": h["source"],
                "timestamp": h["timestamp"],
                "verification_status": h["verification_status"],
            }
            for h in hazards
        ],
    }
