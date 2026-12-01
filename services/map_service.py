"""Odisha Geo-Spatial districts, GeoJSON boundaries, and disaster evidence layers."""

from __future__ import annotations

import copy
import json
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.image_service import SAFE_STORED_FILENAME_RE
from services.location_service import (
    LocationValidationError,
    normalize_timestamp,
    validate_coordinates,
)

DEFAULT_GIS_DIR = Path(__file__).resolve().parent.parent / "data" / "odisha_gis"
DEFAULT_BOUNDARIES_FILE = DEFAULT_GIS_DIR / "odisha_districts.geojson"
DEFAULT_FACILITIES_FILE = DEFAULT_GIS_DIR / "odisha_facilities.json"

APPROXIMATE_BOUNDARY_LABEL = "APPROXIMATE DEMO BOUNDARIES"

PILOT_REGION = {
    "state": "Odisha",
    "country": "India",
    "focus": "Cyclone and flood preparedness and post-disaster assessment",
    "default_district_id": "kendrapara",
    "center": [20.42, 85.95],
    "zoom": 8,
    "boundary_classification": APPROXIMATE_BOUNDARY_LABEL,
    "boundary_note": (
        "APPROXIMATE DEMO BOUNDARIES — simplified fallback district sector polygons "
        "(external open GIS GeoJSON dataset unavailable)."
    ),
}

EVIDENCE_LAYERS: list[dict[str, str]] = [
    {
        "id": "flood_observations",
        "label": "Flood Observations",
        "color": "#38bdf8",
        "description": "Reported inundation, waterlogging, or embankment breach observations.",
    },
    {
        "id": "cyclone_damage",
        "label": "Cyclone Damage Reports",
        "color": "#f59e0b",
        "description": "Reported wind damage, uprooted trees, or roof/structural impact.",
    },
    {
        "id": "blocked_roads",
        "label": "Blocked-Road Reports",
        "color": "#f87171",
        "description": "Reported road closures, debris blockages, or submerged corridors.",
    },
    {
        "id": "infrastructure_damage",
        "label": "Infrastructure Damage",
        "color": "#c084fc",
        "description": "Reported powerline, bridge, telecom, or culvert damage observations.",
    },
    {
        "id": "emergency_facilities",
        "label": "Emergency Facilities",
        "color": "#34d399",
        "description": "Hospitals and cyclone shelters (demonstration sample markers unless verified).",
    },
]

ALLOWED_EVIDENCE_TYPES: frozenset[str] = frozenset(layer["id"] for layer in EVIDENCE_LAYERS)

# Coarse simplified bounding polygon for Odisha coastal/state framing.
ODISHA_STATE_GEOJSON: dict[str, Any] = {
    "type": "Feature",
    "properties": {
        "name": "Odisha (Simplified Pilot Region Outline)",
        "kind": "state_outline",
    },
    "geometry": {
        "type": "Polygon",
        "coordinates": [
            [
                [84.45, 19.05],
                [85.05, 19.35],
                [85.85, 19.80],
                [86.70, 20.30],
                [87.10, 20.85],
                [87.45, 21.55],
                [86.95, 21.95],
                [85.60, 22.10],
                [83.85, 21.85],
                [82.55, 20.55],
                [81.85, 18.80],
                [83.30, 18.30],
                [84.45, 19.05],
            ]
        ],
    },
}


def _rect_geojson(district_id: str, name: str, lat: float, lon: float, dlat: float, dlon: float) -> dict[str, Any]:
    """Create a simplified sector GeoJSON polygon around a district headquarters."""
    return {
        "type": "Feature",
        "properties": {
            "district_id": district_id,
            "name": name,
            "kind": "approximate_district_sector",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [round(lon - dlon, 4), round(lat - dlat, 4)],
                    [round(lon + dlon, 4), round(lat - dlat, 4)],
                    [round(lon + dlon, 4), round(lat + dlat, 4)],
                    [round(lon - dlon, 4), round(lat + dlat, 4)],
                    [round(lon - dlon, 4), round(lat - dlat, 4)],
                ]
            ],
        },
    }


ODISHA_DISTRICTS: dict[str, dict[str, Any]] = {
    "kendrapara": {
        "id": "kendrapara",
        "name": "Kendrapara",
        "priority": True,
        "priority_label": "Priority Pilot District",
        "center": [20.5000, 86.4200],
        "zoom": 10,
        "hazard_profile": "High cyclone landfall & Mahanadi-Brahmani delta flood exposure",
        "boundary": _rect_geojson("kendrapara", "Kendrapara", 20.5000, 86.4200, 0.22, 0.28),
    },
    "jagatsinghpur": {
        "id": "jagatsinghpur",
        "name": "Jagatsinghpur",
        "priority": True,
        "priority_label": "Priority Pilot District",
        "center": [20.2549, 86.1711],
        "zoom": 10,
        "hazard_profile": "Coastal storm surge, Paradip corridor & Devi river basin flooding",
        "boundary": _rect_geojson("jagatsinghpur", "Jagatsinghpur", 20.2549, 86.1711, 0.20, 0.24),
    },
    "balasore": {
        "id": "balasore",
        "name": "Balasore",
        "priority": False,
        "priority_label": "Coastal Pilot District",
        "center": [21.4934, 86.9135],
        "zoom": 10,
        "hazard_profile": "Subarnarekha & Budhabalanga river flood and northern cyclone track",
        "boundary": _rect_geojson("balasore", "Balasore", 21.4934, 86.9135, 0.24, 0.26),
    },
    "bhadrak": {
        "id": "bhadrak",
        "name": "Bhadrak",
        "priority": False,
        "priority_label": "Coastal Pilot District",
        "center": [21.0574, 86.4963],
        "zoom": 10,
        "hazard_profile": "Baitarani delta flooding and Dhamra coastal cyclone exposure",
        "boundary": _rect_geojson("bhadrak", "Bhadrak", 21.0574, 86.4963, 0.21, 0.25),
    },
    "puri": {
        "id": "puri",
        "name": "Puri",
        "priority": False,
        "priority_label": "Coastal Pilot District",
        "center": [19.8135, 85.8312],
        "zoom": 10,
        "hazard_profile": "Severe coastal wind exposure, Chilika rim & Daya-Bhargavi floods",
        "boundary": _rect_geojson("puri", "Puri", 19.8135, 85.8312, 0.22, 0.28),
    },
    "ganjam": {
        "id": "ganjam",
        "name": "Ganjam",
        "priority": False,
        "priority_label": "Coastal Pilot District",
        "center": [19.3875, 84.9964],
        "zoom": 10,
        "hazard_profile": "Rushikulya basin floods and Gopalpur coastal cyclone corridor",
        "boundary": _rect_geojson("ganjam", "Ganjam", 19.3875, 84.9964, 0.26, 0.28),
    },
    "khordha": {
        "id": "khordha",
        "name": "Khordha",
        "priority": False,
        "priority_label": "State Logistics Hub District",
        "center": [20.1820, 85.6164],
        "zoom": 10,
        "hazard_profile": "Regional relief staging, Bhubaneswar corridor & Mahanadi spillways",
        "boundary": _rect_geojson("khordha", "Khordha", 20.1820, 85.6164, 0.22, 0.25),
    },
}

# Strictly labeled sample demonstration markers for UI/routing walkthroughs only.
SIMULATED_DEMO_EVIDENCE: list[dict[str, Any]] = [
    {
        "id": "DEMO-KDP-FLOOD-01",
        "district_id": "kendrapara",
        "title": "Sample Flood Observation — Kendrapara East Sector",
        "description": "Sample marker illustrating waterlogging report placement (NOT a live incident).",
        "evidence_type": "flood_observations",
        "location": {"lat": 20.5120, "lon": 86.4650, "label": "Kendrapara East Demo Point"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Only)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-KDP-ROAD-01",
        "district_id": "kendrapara",
        "title": "Sample Blocked-Road Report — Marshaghai Corridor",
        "description": "Sample hazard marker demonstrating road-obstruction warning behavior (NOT live).",
        "evidence_type": "blocked_roads",
        "location": {"lat": 20.4710, "lon": 86.3820, "label": "Marshaghai Demo Corridor"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Only)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-KDP-FAC-01",
        "district_id": "kendrapara",
        "title": "Sample Facility Marker — Kendrapara District Hospital Area",
        "description": "Demonstration routing destination near Kendrapara town center.",
        "evidence_type": "emergency_facilities",
        "facility_category": "hospital",
        "location": {"lat": 20.4975, "lon": 86.4180, "label": "Kendrapara Town Demo Facility"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Facility Marker)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-JGT-CYC-01",
        "district_id": "jagatsinghpur",
        "title": "Sample Cyclone Damage Report — Erasama Demo Sector",
        "description": "Sample marker for cyclone wind damage reporting workflow (NOT live).",
        "evidence_type": "cyclone_damage",
        "location": {"lat": 20.1950, "lon": 86.3520, "label": "Erasama Demo Point"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Only)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-JGT-INF-01",
        "district_id": "jagatsinghpur",
        "title": "Sample Infrastructure Observation — Paradip Approach",
        "description": "Sample marker illustrating utility/infrastructure observation layer (NOT live).",
        "evidence_type": "infrastructure_damage",
        "location": {"lat": 20.3050, "lon": 86.5850, "label": "Paradip Approach Demo Point"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Only)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-JGT-FAC-01",
        "district_id": "jagatsinghpur",
        "title": "Sample Cyclone Shelter / Hospital Marker — Jagatsinghpur",
        "description": "Demonstration routing destination near Jagatsinghpur town.",
        "evidence_type": "emergency_facilities",
        "facility_category": "cyclone_shelter",
        "location": {"lat": 20.2565, "lon": 86.1705, "label": "Jagatsinghpur Demo Facility"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Facility Marker)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
    {
        "id": "DEMO-PURI-FAC-01",
        "district_id": "puri",
        "title": "Sample Facility Marker — Puri Coastal Staging Point",
        "description": "Demonstration routing endpoint near Puri town.",
        "evidence_type": "emergency_facilities",
        "facility_category": "emergency_service",
        "location": {"lat": 19.8135, "lon": 85.8312, "label": "Puri Town Demo Facility"},
        "source": "SIMULATED DEMONSTRATION DATA (Sample Facility Marker)",
        "timestamp": "2026-12-01T00:00:00+00:00",
        "verification_status": "simulated_demonstration",
        "confidence": None,
        "is_simulated": True,
        "dataset_classification": "SIMULATED DEMONSTRATION DATA",
    },
]


class EvidenceValidationError(Exception):
    """Raised when disaster evidence submission fails validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validate_geojson_geometry(geometry: Any) -> bool:
    """Return True when a GeoJSON geometry is a valid non-empty Polygon or MultiPolygon."""
    if not isinstance(geometry, dict):
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Polygon":
        return isinstance(coords, list) and len(coords) > 0 and isinstance(coords[0], list) and len(coords[0]) >= 4
    if gtype == "MultiPolygon":
        return (
            isinstance(coords, list)
            and len(coords) > 0
            and isinstance(coords[0], list)
            and len(coords[0]) > 0
            and isinstance(coords[0][0], list)
            and len(coords[0][0]) >= 4
        )
    return False


_BOUNDARY_CACHE: dict[Path, tuple[int | None, tuple[dict[str, dict[str, Any]], dict[str, Any]]]] = {}
_FACILITIES_CACHE: dict[Path, tuple[int | None, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()

_FALLBACK_DISTRICTS: dict[str, dict[str, Any]] = {
    key: {
        **val,
        "boundary_classification": APPROXIMATE_BOUNDARY_LABEL,
        "boundary_source": "Approximate Demo Sector Polygon (Fallback)",
    }
    for key, val in ODISHA_DISTRICTS.items()
}
_FALLBACK_META: dict[str, Any] = {
    "loaded_from_file": False,
    "boundary_classification": APPROXIMATE_BOUNDARY_LABEL,
    "source": "Fallback simplified demonstration polygons",
    "licence": "Internal demonstration geometry",
    "retrieved_at_utc": None,
    "note": (
        "APPROXIMATE DEMO BOUNDARIES — external open GIS boundary file unavailable or not loaded."
    ),
}
_EMPTY_FACILITIES_RESULT: dict[str, Any] = {
    "available": False,
    "source": None,
    "licence": None,
    "retrieved_at_utc": None,
    "facilities": [],
    "invalid_skipped": 0,
    "notice": (
        "No local OpenStreetMap facility dataset loaded. Facility markers shown are "
        "SIMULATED DEMONSTRATION DATA only and require official local verification."
    ),
}


def _file_mtime_ns(path: Path) -> int | None:
    try:
        st = path.stat()
        return st.st_mtime_ns
    except OSError:
        return None


def load_local_district_boundaries(
    geojson_path: str | Path | None = None,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Load validated local Odisha district GeoJSON or fall back to labeled demo boundaries."""
    target_path = (Path(geojson_path) if geojson_path is not None else DEFAULT_BOUNDARIES_FILE).resolve()
    mtime_ns = _file_mtime_ns(target_path)

    with _CACHE_LOCK:
        cached = _BOUNDARY_CACHE.get(target_path)
        if cached is not None and cached[0] == mtime_ns:
            return cached[1]

    if mtime_ns is None or not target_path.is_file():
        result = (_FALLBACK_DISTRICTS, _FALLBACK_META)
        with _CACHE_LOCK:
            _BOUNDARY_CACHE[target_path] = (mtime_ns, result)
        return result

    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _FALLBACK_DISTRICTS, _FALLBACK_META

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        return _FALLBACK_DISTRICTS, _FALLBACK_META

    features = payload.get("features")
    if not isinstance(features, list):
        return _FALLBACK_DISTRICTS, _FALLBACK_META

    districts = copy.deepcopy(_FALLBACK_DISTRICTS)
    updated_count = 0
    for feat in features:
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            continue
        props = feat.get("properties")
        geom = feat.get("geometry")
        if not isinstance(props, dict) or not _validate_geojson_geometry(geom):
            continue
        did = str(props.get("district_id", "")).strip().lower()
        if did not in districts:
            continue

        districts[did]["boundary"] = feat
        districts[did]["boundary_classification"] = "OPEN_GIS_DATASET"
        districts[did]["boundary_source"] = str(props.get("source") or "Local GeoJSON dataset")
        districts[did]["boundary_licence"] = str(props.get("licence") or "Open Data Licence")
        districts[did]["boundary_retrieved_at"] = props.get("retrieved_at_utc")
        if isinstance(props.get("center"), list) and len(props["center"]) == 2:
            try:
                c_lat, c_lon = validate_coordinates(props["center"][0], props["center"][1])
                districts[did]["center"] = [c_lat, c_lon]
            except LocationValidationError:
                pass
        updated_count += 1

    if updated_count == 0:
        return _FALLBACK_DISTRICTS, _FALLBACK_META

    file_meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    meta = {
        "loaded_from_file": True,
        "loaded_districts_count": updated_count,
        "boundary_classification": (
            "OPEN_GIS_DATASET" if updated_count == len(districts) else "MIXED_GIS_AND_APPROXIMATE"
        ),
        "source": file_meta.get("source", "Local Open GeoJSON"),
        "licence": file_meta.get("licence", "ODbL 1.0"),
        "attribution": file_meta.get("attribution", "© OpenStreetMap contributors"),
        "retrieved_at_utc": file_meta.get("retrieved_at_utc"),
        "note": f"Loaded {updated_count} district GeoJSON boundaries from local open GIS file.",
    }
    result = (districts, meta)
    with _CACHE_LOCK:
        _BOUNDARY_CACHE[target_path] = (mtime_ns, result)
    return result


def load_local_facilities(facilities_path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate locally stored OpenStreetMap facilities if available."""
    target_path = (Path(facilities_path) if facilities_path is not None else DEFAULT_FACILITIES_FILE).resolve()
    mtime_ns = _file_mtime_ns(target_path)

    with _CACHE_LOCK:
        cached = _FACILITIES_CACHE.get(target_path)
        if cached is not None and cached[0] == mtime_ns:
            return cached[1]

    if mtime_ns is None or not target_path.is_file():
        with _CACHE_LOCK:
            _FACILITIES_CACHE[target_path] = (mtime_ns, _EMPTY_FACILITIES_RESULT)
        return _EMPTY_FACILITIES_RESULT

    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _EMPTY_FACILITIES_RESULT

    raw_list = payload.get("facilities") if isinstance(payload, dict) else None
    if not isinstance(raw_list, list):
        return _EMPTY_FACILITIES_RESULT

    valid_items: list[dict[str, Any]] = []
    skipped = 0
    for item in raw_list:
        if not isinstance(item, dict):
            skipped += 1
            continue
        name = str(item.get("name") or "").strip()
        district_id = str(item.get("district_id") or "").strip().lower()
        category = str(item.get("category") or "").strip()
        if not name or district_id not in ODISHA_DISTRICTS or not category:
            skipped += 1
            continue
        try:
            lat, lon = validate_coordinates(item.get("lat"), item.get("lon"))
        except LocationValidationError:
            skipped += 1
            continue

        valid_items.append(
            {
                "id": str(item.get("id") or f"FAC-{len(valid_items) + 1}"),
                "district_id": district_id,
                "title": name,
                "description": f"Mapped {category} ({item.get('osm_tag', 'OSM')}) — requires local verification.",
                "evidence_type": "emergency_facilities",
                "facility_category": category,
                "location": {"lat": lat, "lon": lon, "label": name},
                "source": str(item.get("source") or "OpenStreetMap"),
                "timestamp": item.get("last_updated") or item.get("retrieved_at_utc") or "Unknown",
                "verification_status": "osm_mapped_unverified",
                "local_verification_required": True,
                "confidence": None,
                "is_simulated": False,
                "dataset_classification": "OSM MAPPED (LOCAL VERIFICATION REQUIRED)",
            }
        )

    meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    result = {
        "available": True,
        "source": meta.get("source", "OpenStreetMap"),
        "licence": meta.get("licence", "ODbL 1.0"),
        "retrieved_at_utc": meta.get("retrieved_at_utc"),
        "facilities": valid_items,
        "invalid_skipped": skipped,
        "notice": meta.get(
            "verification_notice",
            "Mapped facilities require local official verification before dispatch.",
        ),
    }
    with _CACHE_LOCK:
        _FACILITIES_CACHE[target_path] = (mtime_ns, result)
    return result


def get_district(district_id: str, geojson_path: str | Path | None = None) -> dict[str, Any]:
    """Return a single Odisha district record or raise EvidenceValidationError."""
    if not isinstance(district_id, str):
        raise EvidenceValidationError("Invalid district identifier.", status_code=400)
    key = district_id.strip().lower()
    districts, _ = load_local_district_boundaries(geojson_path)
    if key not in districts:
        raise EvidenceValidationError(
            "Unknown district. Select one of the Odisha pilot districts.",
            status_code=404,
        )
    return districts[key]


def list_districts_payload(geojson_path: str | Path | None = None) -> dict[str, Any]:
    """Return pilot region metadata, Odisha boundary, and ordered district list."""
    districts, boundary_meta = load_local_district_boundaries(geojson_path)
    ordered = sorted(
        districts.values(),
        key=lambda d: (0 if d["priority"] else 1, d["name"]),
    )
    pilot = dict(PILOT_REGION)
    pilot["boundary_classification"] = boundary_meta["boundary_classification"]
    pilot["boundary_note"] = boundary_meta["note"]
    pilot["boundary_source"] = boundary_meta["source"]
    pilot["boundary_licence"] = boundary_meta["licence"]
    pilot["boundary_retrieved_at_utc"] = boundary_meta["retrieved_at_utc"]

    return {
        "pilot_region": pilot,
        "state_boundary": ODISHA_STATE_GEOJSON,
        "districts": ordered,
    }


class GeoEvidenceStore:
    """Thread-safe in-memory store for user-submitted geospatial evidence & road hazards."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._user_records: list[dict[str, Any]] = []
        self._latest_location: dict[str, Any] | None = None

    def set_latest_location(self, reading_dict: dict[str, Any]) -> None:
        with self._lock:
            self._latest_location = reading_dict

    def get_latest_location(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._latest_location) if self._latest_location else None

    def add_evidence(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate and store a user-submitted incident, road hazard, or image evidence pin."""
        if not isinstance(payload, dict):
            raise EvidenceValidationError("Evidence payload must be a JSON object.")

        district_id = str(payload.get("district_id", "")).strip().lower()
        if district_id not in ODISHA_DISTRICTS:
            raise EvidenceValidationError("Valid Odisha district_id is required.")

        evidence_type = str(payload.get("evidence_type", "")).strip()
        if evidence_type not in ALLOWED_EVIDENCE_TYPES:
            raise EvidenceValidationError(
                "Invalid evidence_type. Must match one of the supported disaster layers."
            )

        try:
            lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
            timestamp = normalize_timestamp(payload.get("timestamp"))
        except LocationValidationError as exc:
            raise EvidenceValidationError(exc.message, status_code=exc.status_code) from exc

        title = str(payload.get("title", "")).strip()
        if not title or len(title) > 120:
            raise EvidenceValidationError("Title is required and must be 120 characters or fewer.")

        source = str(payload.get("source", "")).strip()
        if not source or len(source) > 120:
            raise EvidenceValidationError("Source is required and must be 120 characters or fewer.")

        description = str(payload.get("description", "")).strip()
        if len(description) > 500:
            raise EvidenceValidationError("Description must be 500 characters or fewer.")

        location_label = str(payload.get("location_label", "")).strip()
        if len(location_label) > 100:
            raise EvidenceValidationError("Location label must be 100 characters or fewer.")

        staged_image = payload.get("stored_filename")
        if staged_image is not None and staged_image != "":
            if not isinstance(staged_image, str) or not SAFE_STORED_FILENAME_RE.fullmatch(staged_image.strip()):
                raise EvidenceValidationError("Invalid staged image identifier.")
            staged_image = staged_image.strip()
        else:
            staged_image = None

        record = {
            "id": f"USR-{secrets.token_hex(4).upper()}",
            "district_id": district_id,
            "title": title,
            "description": description or "User-submitted field observation.",
            "evidence_type": evidence_type,
            "location": {
                "lat": lat,
                "lon": lon,
                "label": location_label or f"{ODISHA_DISTRICTS[district_id]['name']} Field Pin",
            },
            "source": source,
            "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
            # User reports start strictly unverified until responder confirmation.
            "verification_status": "unverified",
            "confidence": None,
            "stored_filename": staged_image,
            "is_simulated": False,
            "dataset_classification": "USER SUBMITTED (UNVERIFIED)",
        }

        with self._lock:
            self._user_records.append(record)
        return record

    def list_evidence(
        self,
        district_id: str | None = None,
        include_demo: bool = True,
        facilities_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Return user-submitted records, local mapped facilities (if present), and labeled demo markers."""
        if district_id is not None and district_id != "":
            district_key = district_id.strip().lower()
            if district_key not in ODISHA_DISTRICTS:
                raise EvidenceValidationError("Unknown Odisha district filter.", status_code=404)
        else:
            district_key = None

        with self._lock:
            user_items = [
                item
                for item in self._user_records
                if district_key is None or item["district_id"] == district_key
            ]

        local_fac = load_local_facilities(facilities_path)
        mapped_facilities = [
            item
            for item in local_fac["facilities"]
            if district_key is None or item["district_id"] == district_key
        ]

        demo_items = []
        if include_demo:
            demo_items = [
                item
                for item in SIMULATED_DEMO_EVIDENCE
                if district_key is None or item["district_id"] == district_key
            ]

        all_items = user_items + mapped_facilities + demo_items
        return {
            "layers": EVIDENCE_LAYERS,
            "demo_dataset_label": "SIMULATED DEMONSTRATION DATA",
            "facilities_dataset_available": local_fac["available"],
            "facilities_notice": local_fac["notice"],
            "user_records_count": len(user_items),
            "mapped_facilities_count": len(mapped_facilities),
            "demo_records_count": len(demo_items),
            "items": all_items,
        }

    def list_blocked_road_reports(self, district_id: str | None = None) -> list[dict[str, Any]]:
        """Return all user and demo blocked-road hazard reports for route safety warnings."""
        data = self.list_evidence(district_id=district_id, include_demo=True)
        return [item for item in data["items"] if item["evidence_type"] == "blocked_roads"]
