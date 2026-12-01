"""Automated tests for RESQ-TRACE AI 5-agent decision support, scoring, and export."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from agents.evidence_agent import run_evidence_intelligence_agent
from agents.geo_agent import run_geographic_intelligence_agent
from agents.image_agent import run_image_analysis_agent
from agents.memory_agent import run_disaster_memory_agent
from agents.planning_agent import normalize_priority_weights, run_response_planning_agent
from app import create_app


@pytest.fixture()
def client(tmp_path: Path):
    """Create an isolated Flask test client with temp uploads and SQLite DB."""
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    app.config["DISASTER_MEMORY_DB_PATH"] = str(tmp_path / "memory.db")
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    with app.test_client() as test_client:
        yield test_client, app, tmp_path


def _upload_png(test_client, bg=(12, 24, 48), fg=(245, 158, 11)) -> str:
    img = Image.new("RGB", (140, 105), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 16, 124, 89], fill=fg)
    buf = BytesIO()
    img.save(buf, format="PNG")
    resp = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(buf.getvalue()), "agent_ev.png")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    return resp.get_json()["stored_filename"]


def test_individual_agents_execute_deterministically(client) -> None:
    test_client, app, _ = client
    store = app.extensions["memory_store"]
    geo_store = app.extensions["geo_store"]
    upload_dir = app.config["UPLOAD_FOLDER"]

    fn = _upload_png(test_client)
    rec = store.create_record(
        {
            "district_id": "kendrapara",
            "latitude": 20.5000,
            "longitude": 86.4200,
            "evidence_category": "blocked_roads",
            "title": "Culvert approach submerged",
            "description": "Water across single-lane rural road.",
            "timestamp": "2026-12-01T08:00:00Z",
            "source": "Field Scout 4",
            "stored_filename": fn,
        },
        upload_dir=upload_dir,
    )

    ev_out = run_evidence_intelligence_agent(store, rec["id"], upload_dir)
    assert ev_out["mode"] == "rule_based_deterministic"
    assert ev_out["completeness_ratio"] == 1.0
    assert "Human verification pending" in " ".join(ev_out["missing_information"])

    geo_out = run_geographic_intelligence_agent(rec, store, geo_store, upload_dir, proximity_meters=500.0)
    assert geo_out["district"]["name"] == "Kendrapara"
    assert geo_out["district"]["boundary_classification"] == "APPROXIMATE DEMO BOUNDARIES"
    assert len(geo_out["simulated_demo_facilities"]) >= 1

    img_out = run_image_analysis_agent(rec, upload_dir)
    assert img_out["status"] == "completed"
    assert img_out["object_detection_connected"] is False
    assert img_out["measurements"] is not None

    mem_out = run_disaster_memory_agent(rec, store, upload_dir, proximity_meters=500.0)
    assert mem_out["nearby_history_count"] == 0
    assert mem_out["human_confirmation_required"] is True

    plan_out = run_response_planning_agent(ev_out, geo_out, img_out, mem_out)
    assert plan_out["priority_assessment"]["human_verified"] is False
    assert plan_out["priority_assessment"]["priority_score"] <= 74.0
    actions = [r["action"] for r in plan_out["recommendations"]]
    assert "Perform Human Verification Before Dispatch" in actions


def test_unverified_vs_verified_priority_scoring_and_custom_weights(client) -> None:
    test_client, app, _ = client
    fn = _upload_png(test_client)

    rec = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "jagatsinghpur",
            "latitude": 20.255,
            "longitude": 86.171,
            "evidence_category": "infrastructure_damage",
            "title": "Feeder pole leaning near junction",
            "description": "Reported after gusty winds; awaiting inspection.",
            "source": "Volunteer Unit",
            "stored_filename": fn,
        },
    ).get_json()["record"]

    unverified_run = test_client.post(
        "/api/agents/assess",
        json={"record_id": rec["id"]},
    ).get_json()
    assert unverified_run["ok"] is True
    assert unverified_run["priority_assessment"]["human_verified"] is False
    unv_score = unverified_run["priority_assessment"]["priority_score"]
    assert unv_score <= 74.0

    # Mark verified via human verification control
    verify_resp = test_client.post(
        f"/api/memory/records/{rec['id']}/verify",
        json={"verification_status": "verified", "verifier_note": "Confirmed by Block Engineer"},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.get_json()["record"]["verification_status"] == "verified"

    verified_run = test_client.post(
        "/api/agents/assess",
        json={
            "record_id": rec["id"],
            "weights": {
                "evidence_completeness": 20,
                "verification_status": 40,
                "report_recency": 20,
                "nearby_observations": 10,
                "reported_infrastructure_impact": 10,
            },
        },
    ).get_json()
    assert verified_run["priority_assessment"]["human_verified"] is True
    assert verified_run["priority_assessment"]["priority_score"] > unv_score

    with pytest.raises(ValueError):
        normalize_priority_weights({"verification_status": -5})


def test_missing_evidence_and_conflicting_nearby_reports(client) -> None:
    test_client, _, _ = client
    missing_img_name = f"{'e' * 32}.png"

    # Prior nearby observation with a different category
    r1 = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5000,
            "longitude": 86.4200,
            "evidence_category": "flood_observations",
            "title": "Minor waterlogging",
            "timestamp": "2026-12-01T06:00:00Z",
            "source": "Scout A",
        },
    ).get_json()["record"]

    # Current observation at ~55m distance with conflicting category and missing temp image
    r2 = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "kendrapara",
            "latitude": 20.5005,
            "longitude": 86.4200,
            "evidence_category": "blocked_roads",
            "title": "Road impassable report",
            "timestamp": "2026-12-01T09:00:00Z",
            "source": "Scout B",
            "stored_filename": missing_img_name,
        },
    ).get_json()["record"]

    assess = test_client.post("/api/agents/assess", json={"record_id": r2["id"]}).get_json()
    assert assess["ok"] is True

    agent_map = {ag["agent_id"]: ag for ag in assess["agents"]}
    assert agent_map["image_analysis"]["status"] == "unavailable_missing_image"
    assert len(agent_map["geographic_intelligence"]["conflicts_detected"]) >= 1
    assert len(agent_map["disaster_memory"]["conflicts_detected"]) >= 1
    assert any("missing from temporary storage" in m for m in assess["missing_information"])
    assert any(
        "Reconcile Conflicting Nearby Reports" == rec["action"]
        for rec in assess["recommendations"]
    )
    assert r1["id"] == agent_map["disaster_memory"]["reference_record_id"]


def test_processing_history_export_and_error_handling(client) -> None:
    test_client, _, _ = client

    fn_a = _upload_png(test_client, bg=(10, 20, 40))
    fn_b = _upload_png(test_client, bg=(25, 45, 70))

    r_prev = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "puri",
            "latitude": 19.8135,
            "longitude": 85.8312,
            "evidence_category": "cyclone_damage",
            "title": "Coastal shed check T1",
            "timestamp": "2026-12-01T05:00:00Z",
            "source": "Team Puri",
            "stored_filename": fn_a,
        },
    ).get_json()["record"]

    r_curr = test_client.post(
        "/api/memory/records",
        json={
            "district_id": "puri",
            "latitude": 19.8138,
            "longitude": 85.8315,
            "evidence_category": "cyclone_damage",
            "title": "Coastal shed check T2",
            "timestamp": "2026-12-01T09:00:00Z",
            "source": "Team Puri",
            "stored_filename": fn_b,
        },
    ).get_json()["record"]

    run = test_client.post("/api/agents/assess", json={"record_id": r_curr["id"]}).get_json()
    run_id = run["run_id"]
    mem_agent = next(a for a in run["agents"] if a["agent_id"] == "disaster_memory")
    assert mem_agent["reference_record_id"] == r_prev["id"]
    assert mem_agent["image_comparison"] is not None

    hist = test_client.get("/api/agents/history").get_json()
    assert hist["ok"] is True
    assert any(item["run_id"] == run_id for item in hist["runs"])

    exp_json = test_client.get(f"/api/agents/runs/{run_id}/export?format=json")
    assert exp_json.status_code == 200
    assert "attachment;" in exp_json.headers.get("Content-Disposition", "")
    parsed_exp = json.loads(exp_json.get_data(as_text=True))
    assert parsed_exp["run_id"] == run_id

    exp_md = test_client.get(f"/api/agents/runs/{run_id}/export?format=markdown")
    assert exp_md.status_code == 200
    md_text = exp_md.get_data(as_text=True)
    assert "RESQ-TRACE AI — Incident Assessment Report" in md_text
    assert "Explainable Rule-Based Multi-Agent Decision Support" in md_text

    # Error handling
    assert test_client.post("/api/agents/assess", json={}).status_code == 400
    assert test_client.post("/api/agents/assess", json={"record_id": "MEM-MISSING"}).status_code == 404
    assert test_client.get("/api/agents/runs/RUN-NOPE/export").status_code == 404
    assert (
        test_client.post(
            f"/api/memory/records/{r_curr['id']}/verify",
            json={"verification_status": "magic_verified"},
        ).status_code
        == 400
    )

    # Agent history pagination
    test_client.post("/api/agents/assess", json={"record_id": r_prev["id"]})
    hist_p1 = test_client.get("/api/agents/history?page=1&per_page=1").get_json()
    assert len(hist_p1["runs"]) == 1
    assert hist_p1["pagination"]["total_records"] == 2
    assert hist_p1["pagination"]["has_next"] is True
    assert test_client.get("/api/agents/history?per_page=999").status_code == 400
