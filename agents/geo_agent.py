"""Geospatial coordination and Geographic Intelligence Agent for RESQ-TRACE AI Odisha pilot."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from services.location_service import is_within_odisha_bounds
from services.map_service import (
    GeoEvidenceStore,
    get_district,
    load_local_facilities,
)
from services.memory_service import DisasterMemoryStore, haversine_distance_meters


def summarize_district_geospatial_state(
    store: GeoEvidenceStore,
    district_id: str,
    include_demo: bool = True,
) -> dict[str, Any]:
    """Aggregate structured geospatial records for a district without fabricating AI predictions."""
    district = get_district(district_id)
    evidence = store.list_evidence(district_id=district_id, include_demo=include_demo)
    items = evidence["items"]

    counts_by_layer: dict[str, int] = {}
    unverified_count = 0
    for item in items:
        layer = item["evidence_type"]
        counts_by_layer[layer] = counts_by_layer.get(layer, 0) + 1
        if item.get("verification_status") == "unverified":
            unverified_count += 1

    return {
        "district_id": district["id"],
        "district_name": district["name"],
        "priority": district["priority"],
        "hazard_profile": district["hazard_profile"],
        "user_records_count": evidence["user_records_count"],
        "demo_records_count": evidence["demo_records_count"],
        "unverified_user_reports": unverified_count,
        "counts_by_layer": counts_by_layer,
        "latest_location": store.get_latest_location(),
        "ai_inference_connected": False,
        "assessment_note": (
            "Geospatial summary aggregates user-submitted coordinates and labeled demonstration "
            "records only. Automated disaster prediction is not connected."
        ),
    }


def run_geographic_intelligence_agent(
    record: dict[str, Any],
    memory_store: DisasterMemoryStore,
    geo_store: GeoEvidenceStore,
    upload_dir: str | Path,
    proximity_meters: float = 500.0,
) -> dict[str, Any]:
    """Analyze Odisha district context, nearby incident reports, and mapped vs demo facilities."""
    district = get_district(record["district_id"])
    lat = float(record["latitude"])
    lon = float(record["longitude"])
    in_odisha = is_within_odisha_bounds(lat, lon)

    all_mem = memory_store.list_records(
        district_id=record["district_id"],
        proximity_meters=proximity_meters,
        upload_dir=upload_dir,
    )["records"]

    nearby_reports: list[dict[str, Any]] = []
    conflicting_reports: list[str] = []
    seen_ids = {record["id"]}

    for other in all_mem:
        if other["id"] in seen_ids:
            continue
        dist = haversine_distance_meters(lat, lon, float(other["latitude"]), float(other["longitude"]))
        if dist <= proximity_meters:
            seen_ids.add(other["id"])
            nearby_reports.append(
                {
                    "id": other["id"],
                    "title": other["title"],
                    "evidence_category": other["evidence_category"],
                    "verification_status": other["verification_status"],
                    "timestamp": other["timestamp"],
                    "distance_meters": dist,
                    "source": other["source"],
                }
            )
            if other["evidence_category"] != record["evidence_category"]:
                conflicting_reports.append(
                    f"Nearby observation {other['id']} ({dist} m) reports category "
                    f"'{other['evidence_category']}' vs current '{record['evidence_category']}'."
                )

    # Retrieve facilities clearly separating verified/OSM-unverified vs SIMULATED DEMONSTRATION DATA
    local_fac = load_local_facilities()
    osm_facilities = [
        {
            "id": f["id"],
            "name": f["title"],
            "category": f.get("facility_category"),
            "lat": f["location"]["lat"],
            "lon": f["location"]["lon"],
            "distance_meters": haversine_distance_meters(lat, lon, f["location"]["lat"], f["location"]["lon"]),
            "dataset_classification": f["dataset_classification"],
            "local_verification_required": True,
        }
        for f in local_fac["facilities"]
        if f["district_id"] == district["id"]
    ]

    demo_data = geo_store.list_evidence(district_id=district["id"], include_demo=True)
    demo_facilities = [
        {
            "id": item["id"],
            "name": item["title"],
            "category": item.get("facility_category", "facility"),
            "lat": item["location"]["lat"],
            "lon": item["location"]["lon"],
            "distance_meters": haversine_distance_meters(
                lat, lon, item["location"]["lat"], item["location"]["lon"]
            ),
            "dataset_classification": item["dataset_classification"],
            "is_simulated": True,
        }
        for item in demo_data["items"]
        if item.get("is_simulated") and item.get("evidence_type") == "emergency_facilities"
    ]

    boundary_classification = district.get("boundary_classification", "APPROXIMATE DEMO BOUNDARIES")
    limitations: list[str] = []
    if boundary_classification == "APPROXIMATE DEMO BOUNDARIES":
        limitations.append("District boundary uses APPROXIMATE DEMO BOUNDARIES fallback polygon.")
    if not osm_facilities:
        limitations.append(
            "No local OpenStreetMap facility file loaded; sample facility markers are SIMULATED DEMONSTRATION DATA."
        )
    else:
        limitations.append(
            "Mapped OpenStreetMap facilities require local official verification before dispatch."
        )
    if not in_odisha:
        limitations.append("Observation coordinates lie outside the Odisha pilot region bounds.")

    return {
        "agent_id": "geographic_intelligence",
        "agent_name": "Geographic Intelligence Agent",
        "mode": "rule_based_deterministic",
        "status": "completed_with_warnings" if (conflicting_reports or not in_odisha) else "completed",
        "summary": (
            f"District: {district['name']} ({boundary_classification}). "
            f"Found {len(nearby_reports)} nearby user observation(s) within {proximity_meters} m, "
            f"{len(osm_facilities)} local OSM facilities, and {len(demo_facilities)} simulated demo facility marker(s)."
        ),
        "district": {
            "id": district["id"],
            "name": district["name"],
            "priority": district["priority"],
            "hazard_profile": district["hazard_profile"],
            "boundary_classification": boundary_classification,
            "in_odisha_pilot_region": in_odisha,
        },
        "nearby_reports": nearby_reports,
        "nearby_reports_count": len(nearby_reports),
        "osm_facilities": osm_facilities,
        "simulated_demo_facilities": demo_facilities,
        "conflicts_detected": conflicting_reports,
        "limitations": limitations,
    }
