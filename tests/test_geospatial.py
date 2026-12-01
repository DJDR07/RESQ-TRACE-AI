"""Automated tests for Odisha Geospatial Intelligence, NavIC-ready location, and OSRM routing."""

from __future__ import annotations

import json
import urllib.error
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest

from agents.geo_agent import summarize_district_geospatial_state
from app import create_app
from services.location_service import (
    BROWSER_LOCATION_LABEL,
    LocationValidationError,
    normalize_location_submission,
    validate_coordinates,
)
from services.map_service import (
    APPROXIMATE_BOUNDARY_LABEL,
    load_local_district_boundaries,
    load_local_facilities,
)
from services.routing_service import RoutingServiceError, calculate_osrm_route


@pytest.fixture()
def client(tmp_path: Path):
    """Create an isolated Flask test client."""
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    with app.test_client() as test_client:
        yield test_client, app


class _MockHTTPResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._buf = BytesIO(payload)
        self.status = status

    def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)

    def __enter__(self) -> _MockHTTPResponse:
        return self

    def __exit__(self, *_args) -> None:
        return None


def test_coordinate_validation_rejects_invalid_values() -> None:
    assert validate_coordinates("20.5", "86.42") == (20.5, 86.42)

    for bad_lat, bad_lon in [
        (91.0, 86.4),
        (-90.1, 86.4),
        (20.5, 180.5),
        (20.5, -181.0),
        ("nan", 86.4),
        (float("inf"), 86.4),
        (True, 86.4),
        ("not-a-number", 86.4),
    ]:
        with pytest.raises(LocationValidationError):
            validate_coordinates(bad_lat, bad_lon)


def test_districts_endpoint_and_invalid_district_handling(client) -> None:
    test_client, _ = client

    resp = test_client.get("/api/geo/districts")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["pilot_region"]["state"] == "Odisha"
    assert data["pilot_region"]["default_district_id"] == "kendrapara"

    ids = {d["id"] for d in data["districts"]}
    assert ids == {
        "balasore",
        "bhadrak",
        "kendrapara",
        "jagatsinghpur",
        "puri",
        "ganjam",
        "khordha",
    }
    priorities = {d["id"] for d in data["districts"] if d["priority"]}
    assert priorities == {"kendrapara", "jagatsinghpur"}

    kdp_resp = test_client.get("/api/geo/districts/kendrapara")
    assert kdp_resp.status_code == 200
    assert kdp_resp.get_json()["district"]["name"] == "Kendrapara"

    bad_resp = test_client.get("/api/geo/districts/atlantis")
    assert bad_resp.status_code == 404
    assert bad_resp.get_json()["ok"] is False


def test_location_submission_browser_vs_navic_receiver(client) -> None:
    test_client, _ = client

    # Browser Geolocation must NEVER claim to be NavIC even if extra metadata is sent.
    browser_resp = test_client.post(
        "/api/geo/location",
        json={
            "latitude": 20.5,
            "longitude": 86.42,
            "accuracy_meters": 18.5,
            "timestamp": 1700000000000,
            "source_type": "browser_geolocation",
            "satellite_metadata": {"constellation": "NavIC"},
        },
    )
    assert browser_resp.status_code == 200
    loc = browser_resp.get_json()["location"]
    assert loc["display_label"] == BROWSER_LOCATION_LABEL
    assert loc["navic_confirmed"] is False
    assert loc["satellite_metadata"] is None
    assert loc["in_odisha_pilot_region"] is True

    # NavIC receiver requires receiver_id and does not fabricate metadata.
    missing_rx = test_client.post(
        "/api/geo/location",
        json={"latitude": 20.5, "longitude": 86.42, "source_type": "navic_receiver"},
    )
    assert missing_rx.status_code == 400

    valid_rx = normalize_location_submission(
        {
            "latitude": 20.2549,
            "longitude": 86.1711,
            "accuracy_meters": 2.4,
            "timestamp": "2026-12-01T04:00:00Z",
            "source_type": "navic_receiver",
            "receiver_id": "NAVIC-EVK-07",
            "satellite_metadata": {"constellation": "NavIC", "prns": ["I03", "I06"]},
        }
    )
    assert valid_rx.navic_confirmed is True
    assert valid_rx.receiver_id == "NAVIC-EVK-07"


def test_location_permission_and_invalid_payload_errors(client) -> None:
    test_client, _ = client

    bad_coords = test_client.post(
        "/api/geo/location",
        json={"latitude": 120.0, "longitude": 86.42, "source_type": "browser_geolocation"},
    )
    assert bad_coords.status_code == 400
    assert bad_coords.get_json()["ok"] is False

    bad_source = test_client.post(
        "/api/geo/location",
        json={"latitude": 20.5, "longitude": 86.42, "source_type": "unknown_gps"},
    )
    assert bad_source.status_code == 400


def test_evidence_source_timestamp_validation_and_demo_labeling(client) -> None:
    test_client, _ = client

    # Demonstration items must be strictly labeled SIMULATED DEMONSTRATION DATA.
    demo_resp = test_client.get("/api/geo/evidence?district=kendrapara")
    assert demo_resp.status_code == 200
    demo_data = demo_resp.get_json()
    assert demo_data["demo_dataset_label"] == "SIMULATED DEMONSTRATION DATA"
    assert demo_data["demo_records_count"] >= 1
    assert all(item["is_simulated"] for item in demo_data["items"])

    # Missing source rejected
    no_source = test_client.post(
        "/api/geo/evidence",
        json={
            "district_id": "kendrapara",
            "evidence_type": "blocked_roads",
            "title": "Blocked bridge",
            "latitude": 20.5,
            "longitude": 86.42,
        },
    )
    assert no_source.status_code == 400

    # Bad timestamp rejected
    bad_time = test_client.post(
        "/api/geo/evidence",
        json={
            "district_id": "kendrapara",
            "evidence_type": "blocked_roads",
            "title": "Blocked bridge",
            "source": "Responder Unit 2",
            "timestamp": "not-a-timestamp",
            "latitude": 20.5,
            "longitude": 86.42,
        },
    )
    assert bad_time.status_code == 400

    # Path traversal in optional staged image rejected
    bad_img = test_client.post(
        "/api/geo/evidence",
        json={
            "district_id": "kendrapara",
            "evidence_type": "flood_observations",
            "title": "Waterlogging",
            "source": "Field Scout",
            "latitude": 20.5,
            "longitude": 86.42,
            "stored_filename": "../../secret.png",
        },
    )
    assert bad_img.status_code == 400

    # Valid user-submitted blocked-road hazard report
    valid_ev = test_client.post(
        "/api/geo/evidence",
        json={
            "district_id": "jagatsinghpur",
            "evidence_type": "blocked_roads",
            "title": "Tree across state highway",
            "source": "Local Volunteer",
            "timestamp": "2026-12-01T05:30:00Z",
            "latitude": 20.25,
            "longitude": 86.18,
            "description": "Unverified report awaiting clearance crew.",
        },
    )
    assert valid_ev.status_code == 201
    record = valid_ev.get_json()["evidence"]
    assert record["verification_status"] == "unverified"
    assert record["confidence"] is None
    assert record["is_simulated"] is False

    # Filter without demo records
    user_only = test_client.get("/api/geo/evidence?district=jagatsinghpur&include_demo=false").get_json()
    assert user_only["demo_records_count"] == 0
    assert user_only["user_records_count"] == 1


def test_routing_service_success_and_safety_warnings(client) -> None:
    test_client, app = client
    app.config["OSRM_BASE_URL"] = "https://osrm.example.org"

    mock_osrm_json = json.dumps(
        {
            "code": "Ok",
            "routes": [
                {
                    "distance": 12450.5,
                    "duration": 1140.0,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[86.42, 20.5], [86.45, 20.52]],
                    },
                }
            ],
        }
    ).encode("utf-8")

    with patch("services.routing_service.urllib.request.urlopen", return_value=_MockHTTPResponse(mock_osrm_json)):
        resp = test_client.post(
            "/api/geo/route",
            json={
                "origin_lat": 20.5,
                "origin_lon": 86.42,
                "dest_lat": 20.52,
                "dest_lon": 86.45,
                "district_id": "kendrapara",
            },
        )
    assert resp.status_code == 200
    route = resp.get_json()["route"]
    assert route["provider"] == "https://osrm.example.org"
    assert route["distance_km"] == 12.45
    assert route["duration_minutes"] == 19.0
    assert route["verified_safe_route"] is False
    assert "NOT verified safe" in route["safety_warning"]
    assert route["reported_road_hazards_count"] >= 1


def test_routing_service_failures_and_validation(client) -> None:
    test_client, _ = client

    same_pts = test_client.post(
        "/api/geo/route",
        json={"origin_lat": 20.5, "origin_lon": 86.42, "dest_lat": 20.5, "dest_lon": 86.42},
    )
    assert same_pts.status_code == 400

    with patch(
        "services.routing_service.urllib.request.urlopen",
        side_effect=urllib.error.URLError("connection refused"),
    ):
        down_resp = test_client.post(
            "/api/geo/route",
            json={"origin_lat": 20.5, "origin_lon": 86.42, "dest_lat": 20.55, "dest_lon": 86.46},
        )
    assert down_resp.status_code == 503
    assert down_resp.get_json()["ok"] is False

    with patch(
        "services.routing_service.urllib.request.urlopen",
        return_value=_MockHTTPResponse(b'{"code": "NoRoute", "routes": []}'),
    ):
        with pytest.raises(RoutingServiceError) as exc_info:
            calculate_osrm_route(20.5, 86.42, 20.55, 86.46, "https://router.project-osrm.org")
    assert exc_info.value.status_code == 404


def test_geo_agent_summary_and_dashboard_markup(client) -> None:
    test_client, app = client
    store = app.extensions["geo_store"]
    summary = summarize_district_geospatial_state(store, "kendrapara")
    assert summary["district_id"] == "kendrapara"
    assert summary["priority"] is True
    assert summary["ai_inference_connected"] is False

    html = test_client.get("/").get_data(as_text=True)
    assert "Odisha Geospatial Intelligence" in html
    assert "OpenStreetMap" in html
    assert "NavIC Hardware Receiver Input" in html
    assert "Calculate OSRM Route" in html
    assert "APPROXIMATE DEMO BOUNDARIES" in html
    assert "Facility Filter" in html


def test_geojson_loading_and_missing_data_fallback(tmp_path: Path) -> None:
    missing_path = tmp_path / "does_not_exist.geojson"
    districts_fb, meta_fb = load_local_district_boundaries(missing_path)
    assert meta_fb["loaded_from_file"] is False
    assert meta_fb["boundary_classification"] == APPROXIMATE_BOUNDARY_LABEL
    assert districts_fb["kendrapara"]["boundary_classification"] == APPROXIMATE_BOUNDARY_LABEL

    bad_path = tmp_path / "corrupt.geojson"
    bad_path.write_text("{not valid json", encoding="utf-8")
    _, meta_bad = load_local_district_boundaries(bad_path)
    assert meta_bad["loaded_from_file"] is False
    assert meta_bad["boundary_classification"] == APPROXIMATE_BOUNDARY_LABEL

    valid_geojson = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "geoBoundaries Test",
            "licence": "ODbL 1.0",
            "retrieved_at_utc": "2026-12-01T05:00:00+00:00",
        },
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "district_id": "kendrapara",
                    "name": "Kendrapara",
                    "center": [20.51, 86.43],
                    "source": "geoBoundaries Test",
                    "licence": "ODbL 1.0",
                    "retrieved_at_utc": "2026-12-01T05:00:00+00:00",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[86.2, 20.3], [86.6, 20.3], [86.6, 20.7], [86.2, 20.7], [86.2, 20.3]]],
                },
            }
        ],
    }
    valid_path = tmp_path / "odisha_districts.geojson"
    valid_path.write_text(json.dumps(valid_geojson), encoding="utf-8")
    districts_ok, meta_ok = load_local_district_boundaries(valid_path)
    assert meta_ok["loaded_from_file"] is True
    assert meta_ok["loaded_districts_count"] == 1
    assert districts_ok["kendrapara"]["boundary_classification"] == "OPEN_GIS_DATASET"
    assert districts_ok["kendrapara"]["center"] == [20.51, 86.43]
    assert districts_ok["puri"]["boundary_classification"] == APPROXIMATE_BOUNDARY_LABEL


def test_facility_dataset_loading_and_coordinate_validation(tmp_path: Path) -> None:
    missing_fac = load_local_facilities(tmp_path / "missing_fac.json")
    assert missing_fac["available"] is False
    assert missing_fac["facilities"] == []

    fac_payload = {
        "metadata": {"source": "OpenStreetMap", "licence": "ODbL 1.0"},
        "facilities": [
            {
                "id": "OSM-N-1",
                "district_id": "kendrapara",
                "name": "Sample OSM Clinic",
                "category": "clinic",
                "lat": 20.501,
                "lon": 86.421,
                "source": "OpenStreetMap",
            },
            {
                "id": "OSM-N-BAD-COORD",
                "district_id": "kendrapara",
                "name": "Invalid Lat Facility",
                "category": "hospital",
                "lat": 120.0,
                "lon": 86.4,
            },
            {
                "id": "OSM-N-NO-NAME",
                "district_id": "kendrapara",
                "name": "",
                "category": "hospital",
                "lat": 20.5,
                "lon": 86.4,
            },
        ],
    }
    fac_path = tmp_path / "odisha_facilities.json"
    fac_path.write_text(json.dumps(fac_payload), encoding="utf-8")
    loaded = load_local_facilities(fac_path)
    assert loaded["available"] is True
    assert loaded["invalid_skipped"] == 2
    assert len(loaded["facilities"]) == 1
    assert loaded["facilities"][0]["verification_status"] == "osm_mapped_unverified"
    assert loaded["facilities"][0]["local_verification_required"] is True
