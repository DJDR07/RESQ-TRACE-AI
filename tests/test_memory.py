"""Automated tests for RESQ-TRACE AI Disaster Memory Engine."""

from __future__ import annotations

import sqlite3
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw

from app import create_app
from services.memory_service import haversine_distance_meters


@pytest.fixture()
def client(tmp_path: Path):
    """Create an isolated Flask test client with temp upload dir and SQLite DB."""
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    app.config["DISASTER_MEMORY_DB_PATH"] = str(tmp_path / "memory.db")
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    with app.test_client() as test_client:
        yield test_client, app, tmp_path


def _upload_sample_image(
    test_client,
    size: tuple[int, int] = (120, 90),
    bg_color: tuple[int, int, int] = (12, 24, 48),
    box_color: tuple[int, int, int] = (245, 158, 11),
) -> str:
    img = Image.new("RGB", size, bg_color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, max(12, size[0] - 10), max(12, size[1] - 10)], fill=box_color)
    buf = BytesIO()
    img.save(buf, format="PNG")
    resp = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(buf.getvalue()), "evidence.png")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    return resp.get_json()["stored_filename"]


def test_memory_creation_retrieval_and_sql_safety(client) -> None:
    test_client, _, _ = client

    create_resp = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5001,
            "longitude": 86.4201,
            "evidence_category": "flood_observations",
            "title": "River gauge overflow'; DROP TABLE evidence_records; --",
            "description": "Observation near gauge station.",
            "timestamp": "2026-12-01T08:00:00Z",
            "source": "Field Team 1",
        },
    )
    assert create_resp.status_code == 201
    rec = create_resp.get_json()["record"]
    assert rec["verification_status"] == "unverified"
    assert "DROP TABLE" in rec["title"]

    get_resp = test_client.get(f"/api/memory/records/{rec['id']}")
    assert get_resp.status_code == 200
    fetched = get_resp.get_json()["record"]
    assert fetched["id"] == rec["id"]
    assert fetched["source"] == "Field Team 1"
    assert fetched["image_available"] is False


def test_memory_timestamp_ordering_and_district_category_filtering(client) -> None:
    test_client, _, _ = client

    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5,
            "longitude": 86.42,
            "evidence_category": "flood_observations",
            "title": "Earlier flood report",
            "timestamp": "2026-11-30T10:00:00Z",
            "source": "Observer A",
        },
    )
    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5005,
            "longitude": 86.4205,
            "evidence_category": "blocked_roads",
            "title": "Later road blockage",
            "timestamp": "2026-12-01T10:00:00Z",
            "source": "Observer B",
        },
    )
    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "jagatsinghpur",
            "latitude": 20.25,
            "longitude": 86.17,
            "evidence_category": "cyclone_damage",
            "title": "Jagatsinghpur wind damage",
            "timestamp": "2026-12-01T11:00:00Z",
            "source": "Observer C",
        },
    )

    desc_data = test_client.get("/api/memory/records?sort=desc").get_json()
    assert desc_data["stats"]["total_records"] == 3
    assert desc_data["records"][0]["title"] == "Jagatsinghpur wind damage"
    assert len(desc_data["stats"]["observations_over_time"]) == 2

    asc_kdp = test_client.get("/api/memory/records?district=kendrapara&sort=asc").get_json()
    assert asc_kdp["stats"]["total_records"] == 2
    assert asc_kdp["records"][0]["title"] == "Earlier flood report"

    cat_kdp = test_client.get(
        "/api/memory/records?district=kendrapara&category=blocked_roads"
    ).get_json()
    assert cat_kdp["stats"]["total_records"] == 1
    assert cat_kdp["records"][0]["title"] == "Later road blockage"

    assert test_client.get("/api/memory/records?district=unknown").status_code == 404
    assert test_client.get("/api/memory/records?category=invalid").status_code == 400


def test_location_proximity_grouping_does_not_merge_distant_same_district(client) -> None:
    test_client, _, _ = client

    # Two nearby observations (~110 m apart) in Kendrapara
    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5000,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Point A1",
            "timestamp": "2026-12-01T08:00:00Z",
            "source": "Scout 1",
        },
    )
    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5010,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Point A2",
            "timestamp": "2026-12-01T09:00:00Z",
            "source": "Scout 1",
        },
    )
    # Distant observation (~11 km away) still inside Kendrapara
    dist_m = haversine_distance_meters(20.5000, 86.4200, 20.6000, 86.4200)
    assert dist_m > 5000
    test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.6000,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Distant Point B",
            "timestamp": "2026-12-01T09:30:00Z",
            "source": "Scout 2",
        },
    )

    res = test_client.get("/api/memory/records?district=kendrapara&proximity_m=500").get_json()
    groups = res["location_groups"]
    assert len(groups) == 2
    sizes = sorted(g["records_count"] for g in groups)
    assert sizes == [1, 2]


def test_invalid_coordinates_and_missing_image_handling(client) -> None:
    test_client, _, _ = client

    bad_coord = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "puri",
            "latitude": 99.5,
            "longitude": 85.8,
            "evidence_category": "cyclone_damage",
            "title": "Bad lat",
            "source": "Tester",
        },
    )
    assert bad_coord.status_code == 400

    bad_img = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "puri",
            "latitude": 19.81,
            "longitude": 85.83,
            "evidence_category": "cyclone_damage",
            "title": "Traversal attempt",
            "source": "Tester",
            "stored_filename": "../../etc/passwd",
        },
    )
    assert bad_img.status_code == 400

    missing_img_name = f"{'d' * 32}.png"
    rec_resp = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "puri",
            "latitude": 19.81,
            "longitude": 85.83,
            "evidence_category": "cyclone_damage",
            "title": "Deleted temp image record",
            "source": "Tester",
            "stored_filename": missing_img_name,
        },
    )
    assert rec_resp.status_code == 201
    rec = rec_resp.get_json()["record"]
    assert rec["image_available"] is False
    assert rec["preview_url"] is None


def test_same_location_image_comparison_and_comparability_guards(client) -> None:
    test_client, _, _ = client

    img_a = _upload_sample_image(test_client, size=(120, 90), bg_color=(15, 30, 60))
    img_b = _upload_sample_image(test_client, size=(120, 90), bg_color=(30, 50, 80))
    img_wide = _upload_sample_image(test_client, size=(240, 60), bg_color=(30, 50, 80))

    r_a = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5000,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Before image",
            "timestamp": "2026-12-01T06:00:00Z",
            "source": "Unit 1",
            "stored_filename": img_a,
        },
    ).get_json()["record"]

    r_b = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5005,
            "longitude": 86.4205,
            "evidence_category": "flood_observations",
            "title": "After image",
            "timestamp": "2026-12-01T09:00:00Z",
            "source": "Unit 1",
            "stored_filename": img_b,
        },
    ).get_json()["record"]

    r_wide = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5002,
            "longitude": 86.4202,
            "evidence_category": "flood_observations",
            "title": "Incomparable framing",
            "timestamp": "2026-12-01T10:00:00Z",
            "source": "Unit 1",
            "stored_filename": img_wide,
        },
    ).get_json()["record"]

    r_far = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.6200,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Far location",
            "timestamp": "2026-12-01T10:30:00Z",
            "source": "Unit 2",
            "stored_filename": img_b,
        },
    ).get_json()["record"]

    cmp_ok = test_client.post(
        "/api/memory/compare",
        json={"record_id_a": r_a["id"], "record_id_b": r_b["id"], "proximity_meters": 500},
    )
    assert cmp_ok.status_code == 200
    payload = cmp_ok.get_json()
    assert payload["ok"] is True
    assert payload["human_verification_required"] is True
    assert "PRELIMINARY" in payload["preliminary_notice"]
    assert payload["similarity"]["comparable"] is True
    assert 0.0 <= payload["similarity"]["pixel_similarity_percent"] <= 100.0

    # Aspect ratio mismatch withholds pixel similarity
    cmp_incomp = test_client.post(
        "/api/memory/compare",
        json={"record_id_a": r_a["id"], "record_id_b": r_wide["id"]},
    )
    assert cmp_incomp.status_code == 200
    assert cmp_incomp.get_json()["similarity"]["comparable"] is False
    assert cmp_incomp.get_json()["similarity"]["pixel_similarity_percent"] is None

    # Distant locations blocked from comparison
    cmp_far = test_client.post(
        "/api/memory/compare",
        json={"record_id_a": r_a["id"], "record_id_b": r_far["id"]},
    )
    assert cmp_far.status_code == 400


def test_database_error_handling_and_health_integration(client) -> None:
    test_client, _, _ = client

    health = test_client.get("/health").get_json()
    assert health["checks"]["disaster_memory_db"] == "ok"

    # Submitting via geospatial evidence endpoint also persists to Disaster Memory
    geo_resp = test_client.post(
        "/api/geo/evidence",
        json={
            "district_id": "jagatsinghpur",
            "evidence_type": "blocked_roads",
            "title": "Synced hazard",
            "source": "Responder X",
            "latitude": 20.255,
            "longitude": 86.172,
        },
    )
    assert geo_resp.status_code == 201
    mem_list = test_client.get("/api/memory/records?district=jagatsinghpur").get_json()
    assert mem_list["stats"]["total_records"] == 1

    # Simulate SQLite database error safely without leaking paths or stack traces
    with patch("services.memory_service.sqlite3.connect", side_effect=sqlite3.OperationalError("disk error")):
        err_resp = test_client.get("/api/memory/records")
    assert err_resp.status_code == 500
    err_json = err_resp.get_json()
    assert err_json["ok"] is False
    assert "disk error" not in err_json["error"]


def test_sqlite_persisted_records_appear_on_geo_map_after_restart(tmp_path: Path) -> None:
    db_file = tmp_path / "restart_memory.db"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    app1 = create_app("testing")
    app1.config["UPLOAD_FOLDER"] = str(uploads_dir)
    app1.config["DISASTER_MEMORY_DB_PATH"] = str(db_file)
    with app1.test_client() as c1:
        post_resp = c1.post(
            "/api/memory/records",
            json={
                "district_id": "kendrapara",
                "latitude": 20.501,
                "longitude": 86.421,
                "evidence_category": "blocked_roads",
                "title": "Persisted across restart",
                "source": "Restart Test",
            },
        )
        assert post_resp.status_code == 201
        assert c1.get("/favicon.ico").status_code == 204

    # Simulate a normal server restart with a fresh app instance using the same SQLite DB
    app2 = create_app("testing")
    app2.config["UPLOAD_FOLDER"] = str(uploads_dir)
    app2.config["DISASTER_MEMORY_DB_PATH"] = str(db_file)
    with app2.test_client() as c2:
        mem_data = c2.get("/api/memory/records").get_json()
        assert mem_data["stats"]["total_records"] == 1
        geo_data = c2.get("/api/geo/evidence?district=kendrapara&include_demo=false").get_json()
        assert geo_data["user_records_count"] == 1
        assert geo_data["items"][0]["title"] == "Persisted across restart"


def test_memory_pagination_and_indexed_nearby_query(client) -> None:
    test_client, app, _ = client

    for i in range(5):
        resp = test_client.post(
            "/api/memory/records",
            json={
                "district_id": "kendrapara",
                "latitude": 20.5000 + i * 0.0002,
                "longitude": 86.4200,
                "evidence_category": "flood_observations",
                "title": f"Paginated obs {i}",
                "timestamp": f"2026-12-01T0{i}:00:00Z",
                "source": "Pagination Tester",
            },
        )
        assert resp.status_code == 201

    page1 = test_client.get("/api/memory/records?page=1&per_page=2&sort=asc").get_json()
    assert len(page1["records"]) == 2
    assert page1["records"][0]["title"] == "Paginated obs 0"
    assert page1["stats"]["total_records"] == 5
    assert page1["pagination"]["total_pages"] == 3
    assert page1["pagination"]["has_next"] is True
    assert page1["pagination"]["has_prev"] is False

    page3 = test_client.get("/api/memory/records?page=3&per_page=2&sort=asc").get_json()
    assert len(page3["records"]) == 1
    assert page3["pagination"]["has_next"] is False
    assert page3["pagination"]["has_prev"] is True

    assert test_client.get("/api/memory/records?page=0").status_code == 400
    assert test_client.get("/api/memory/records?per_page=500").status_code == 400
    assert test_client.get("/api/memory/records?page=abc").status_code == 400

    store = app.extensions["memory_store"]
    nearby = store.list_nearby_records("kendrapara", 20.5000, 86.4200, proximity_meters=50.0)
    assert len(nearby) >= 2
