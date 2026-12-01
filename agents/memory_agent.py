"""Disaster Memory Agent — compares current evidence against prior nearby observations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from services.memory_service import (
    DisasterMemoryStore,
    MemoryServiceError,
    compare_memory_images,
    haversine_distance_meters,
)


def run_disaster_memory_agent(
    record: dict[str, Any],
    memory_store: DisasterMemoryStore,
    upload_dir: str | Path,
    proximity_meters: float = 500.0,
    max_pixels: int = 25_000_000,
    nearby_records: list[dict[str, Any]] | None = None,
    precomputed_image_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare current observation with prior nearby observations in SQLite Disaster Memory."""
    if nearby_records is not None:
        nearby_history = list(nearby_records)
    else:
        nearby_history = memory_store.list_nearby_records(
            district_id=record["district_id"],
            latitude=float(record["latitude"]),
            longitude=float(record["longitude"]),
            proximity_meters=proximity_meters,
            exclude_id=record["id"],
            upload_dir=upload_dir,
        )
    nearby_history.sort(key=lambda item: item["timestamp"])

    prior_observations = [
        item for item in nearby_history if item["timestamp"] <= record["timestamp"]
    ]
    reference_prior = prior_observations[-1] if prior_observations else (nearby_history[-1] if nearby_history else None)

    measured_changes: list[str] = []
    conflicts_detected: list[str] = []
    image_comparison: dict[str, Any] | None = None

    if not nearby_history:
        measured_changes.append(
            f"No prior observations exist within {proximity_meters} m of this coordinate in Disaster Memory."
        )
    else:
        measured_changes.append(
            f"Found {len(nearby_history)} other observation(s) within {proximity_meters} m "
            f"(earliest: {nearby_history[0]['timestamp']}, latest: {nearby_history[-1]['timestamp']})."
        )
        categories = {item["evidence_category"] for item in nearby_history} | {record["evidence_category"]}
        if len(categories) > 1:
            conflicts_detected.append(
                f"Multiple evidence categories recorded at this location: {', '.join(sorted(categories))}."
            )

        statuses = {item["verification_status"] for item in nearby_history} | {record["verification_status"]}
        if "verified" in statuses and "unverified" in statuses:
            measured_changes.append(
                "Location cluster contains a mix of human-verified and unverified reports."
            )

        if (
            reference_prior is not None
            and record.get("image_available")
            and reference_prior.get("image_available")
        ):
            try:
                image_comparison = compare_memory_images(
                    store=memory_store,
                    record_id_a=reference_prior["id"],
                    record_id_b=record["id"],
                    upload_dir=upload_dir,
                    proximity_meters=proximity_meters,
                    max_pixels=max_pixels,
                    record_a_override=reference_prior,
                    record_b_override=record,
                    precomputed_metrics_b=precomputed_image_metrics,
                )
                if image_comparison["similarity"]["comparable"]:
                    measured_changes.append(
                        f"Preliminary pixel comparison vs {reference_prior['id']}: "
                        f"brightness delta {image_comparison['deltas']['brightness_percent_diff']:+.1f}%, "
                        f"pixel similarity {image_comparison['similarity']['pixel_similarity_percent']}%."
                    )
                else:
                    measured_changes.append(
                        f"Image comparison vs {reference_prior['id']} withheld pixel similarity due to "
                        "aspect ratio mismatch."
                    )
            except MemoryServiceError as exc:
                measured_changes.append(f"Image comparison skipped: {exc.message}")

    return {
        "agent_id": "disaster_memory",
        "agent_name": "Disaster Memory Agent",
        "mode": "rule_based_deterministic",
        "status": "completed_with_warnings" if conflicts_detected else "completed",
        "summary": (
            f"Compared against {len(nearby_history)} nearby historical record(s) within {proximity_meters} m."
        ),
        "nearby_history_count": len(nearby_history),
        "prior_observations_count": len(prior_observations),
        "reference_record_id": reference_prior["id"] if reference_prior else None,
        "measured_changes": measured_changes,
        "human_confirmed_disaster_changes": [
            r["id"] for r in nearby_history if r["verification_status"] == "verified"
        ],
        "human_confirmation_required": True,
        "image_comparison": image_comparison,
        "conflicts_detected": conflicts_detected,
        "epistemic_note": (
            "Measured signal or report differences are preliminary observations only and do NOT "
            "confirm disaster escalation without human verification."
        ),
    }
