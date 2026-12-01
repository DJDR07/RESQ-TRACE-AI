"""NavIC-ready location validation and normalization service for RESQ-TRACE AI."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

ALLOWED_SOURCE_TYPES: frozenset[str] = frozenset(
    {"browser_geolocation", "navic_receiver", "manual_pin"}
)

# Coarse bounding box for Odisha, India (pilot region context check only).
ODISHA_BOUNDS: dict[str, float] = {
    "min_lat": 17.78,
    "max_lat": 22.57,
    "min_lon": 81.37,
    "max_lon": 87.53,
}

BROWSER_LOCATION_LABEL = "Device GNSS location — satellite source not identified"
MANUAL_LOCATION_LABEL = "Manual map pin — unverified user coordinate"
NAVIC_UNVERIFIED_LABEL = "External receiver input — NavIC hardware metadata unverified"
NAVIC_VERIFIED_LABEL = "Compatible NavIC receiver input — hardware metadata provided"


class LocationValidationError(Exception):
    """Raised when coordinate or location receiver input is invalid."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class LocationReading:
    """Normalized location reading supporting browser GNSS and future NavIC receivers."""

    latitude: float
    longitude: float
    timestamp: str
    accuracy_meters: float | None
    source_type: str
    receiver_id: str | None
    satellite_metadata: dict[str, Any] | None
    display_label: str
    navic_confirmed: bool
    in_odisha_pilot_region: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_coordinates(latitude: Any, longitude: Any) -> tuple[float, float]:
    """Validate and return finite WGS-84 latitude and longitude values."""
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise LocationValidationError("Latitude and longitude must be numeric values.")

    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise LocationValidationError("Latitude and longitude must be valid numbers.") from exc

    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise LocationValidationError("Latitude and longitude must be finite numbers.")
    if not (-90.0 <= lat <= 90.0):
        raise LocationValidationError("Latitude must be between -90 and 90 degrees.")
    if not (-180.0 <= lon <= 180.0):
        raise LocationValidationError("Longitude must be between -180 and 180 degrees.")

    return round(lat, 6), round(lon, 6)


def normalize_timestamp(value: Any) -> str:
    """Normalize an ISO-8601 string or epoch timestamp into UTC ISO-8601."""
    if value is None or value == "":
        return datetime.now(timezone.utc).isoformat()

    if isinstance(value, bool):
        raise LocationValidationError("Timestamp must be an ISO-8601 string or epoch number.")

    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or float(value) < 0:
            raise LocationValidationError("Epoch timestamp must be a non-negative finite number.")
        seconds = float(value) / 1000.0 if float(value) > 1e12 else float(value)
        try:
            return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
        except (OSError, OverflowError, ValueError) as exc:
            raise LocationValidationError("Epoch timestamp is out of valid range.") from exc

    if isinstance(value, str):
        cleaned = value.strip()
        if len(cleaned) > 64:
            raise LocationValidationError("Timestamp string is too long.")
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(cleaned)
        except ValueError as exc:
            raise LocationValidationError("Timestamp must be a valid ISO-8601 datetime.") from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()

    raise LocationValidationError("Unsupported timestamp format.")


def is_within_odisha_bounds(lat: float, lon: float) -> bool:
    """Return True if coordinates fall within the Odisha coarse bounding box."""
    return (
        ODISHA_BOUNDS["min_lat"] <= lat <= ODISHA_BOUNDS["max_lat"]
        and ODISHA_BOUNDS["min_lon"] <= lon <= ODISHA_BOUNDS["max_lon"]
    )


def _validate_accuracy(accuracy_raw: Any) -> float | None:
    if accuracy_raw is None or accuracy_raw == "":
        return None
    if isinstance(accuracy_raw, bool):
        raise LocationValidationError("Accuracy must be a positive number in meters.")
    try:
        accuracy = float(accuracy_raw)
    except (TypeError, ValueError) as exc:
        raise LocationValidationError("Accuracy must be a valid number in meters.") from exc
    if not math.isfinite(accuracy) or accuracy < 0 or accuracy > 100_000:
        raise LocationValidationError("Accuracy must be between 0 and 100,000 meters.")
    return round(accuracy, 2)


def _validate_receiver_id(receiver_raw: Any) -> str | None:
    if receiver_raw is None or receiver_raw == "":
        return None
    if not isinstance(receiver_raw, str):
        raise LocationValidationError("Receiver identity must be a string.")
    cleaned = receiver_raw.strip()
    if len(cleaned) > 80:
        raise LocationValidationError("Receiver identity must be 80 characters or fewer.")
    return cleaned or None


def _validate_satellite_metadata(meta_raw: Any) -> dict[str, Any] | None:
    if meta_raw is None:
        return None
    if not isinstance(meta_raw, dict):
        raise LocationValidationError("Satellite metadata must be a JSON object when provided.")
    if len(meta_raw) > 12:
        raise LocationValidationError("Satellite metadata contains too many fields.")
    sanitized: dict[str, Any] = {}
    for key, val in meta_raw.items():
        if not isinstance(key, str) or not key.strip() or len(key) > 40:
            raise LocationValidationError("Invalid satellite metadata key.")
        if isinstance(val, (str, int, float, bool)) or val is None:
            if isinstance(val, str) and len(val) > 120:
                raise LocationValidationError("Satellite metadata string value is too long.")
            sanitized[key.strip()] = val
        elif isinstance(val, list) and len(val) <= 32:
            sanitized[key.strip()] = val
        else:
            raise LocationValidationError("Unsupported satellite metadata field value.")
    return sanitized or None


def normalize_location_submission(payload: dict[str, Any]) -> LocationReading:
    """Validate and normalize browser GNSS, manual pin, or future NavIC receiver input."""
    if not isinstance(payload, dict):
        raise LocationValidationError("Location payload must be a JSON object.")

    lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
    timestamp = normalize_timestamp(payload.get("timestamp"))
    accuracy = _validate_accuracy(payload.get("accuracy_meters"))

    source_type = payload.get("source_type", "browser_geolocation")
    if not isinstance(source_type, str) or source_type not in ALLOWED_SOURCE_TYPES:
        raise LocationValidationError(
            "Invalid source_type. Allowed values: browser_geolocation, navic_receiver, manual_pin."
        )

    receiver_id = _validate_receiver_id(payload.get("receiver_id"))
    satellite_metadata = _validate_satellite_metadata(payload.get("satellite_metadata"))

    if source_type == "browser_geolocation":
        # Browser Geolocation API never identifies the underlying GNSS constellation.
        display_label = BROWSER_LOCATION_LABEL
        navic_confirmed = False
        satellite_metadata = None
        receiver_id = receiver_id or "browser_geolocation_api"
    elif source_type == "manual_pin":
        display_label = MANUAL_LOCATION_LABEL
        navic_confirmed = False
    else:
        # Future NavIC receiver input: never fabricate satellite info; require genuine metadata.
        if not receiver_id:
            raise LocationValidationError(
                "NavIC receiver submissions require a receiver_id identifier."
            )
        has_constellation = bool(
            satellite_metadata
            and str(satellite_metadata.get("constellation", "")).upper() in {"NAVIC", "IRNSS"}
        )
        navic_confirmed = has_constellation
        display_label = NAVIC_VERIFIED_LABEL if has_constellation else NAVIC_UNVERIFIED_LABEL

    return LocationReading(
        latitude=lat,
        longitude=lon,
        timestamp=timestamp,
        accuracy_meters=accuracy,
        source_type=source_type,
        receiver_id=receiver_id,
        satellite_metadata=satellite_metadata,
        display_label=display_label,
        navic_confirmed=navic_confirmed,
        in_odisha_pilot_region=is_within_odisha_bounds(lat, lon),
    )
