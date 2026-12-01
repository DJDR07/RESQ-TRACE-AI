"""Evidence Intelligence Agent — deterministic rule-based intake & completeness check."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.location_service import is_within_odisha_bounds
from services.memory_service import DisasterMemoryStore


def _parse_utc(ts_str: str) -> datetime | None:
    try:
        cleaned = ts_str.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, AttributeError):
        return None


def run_evidence_intelligence_agent(
    memory_store: DisasterMemoryStore,
    record_id: str,
    upload_dir: str | Path,
) -> dict[str, Any]:
    """Collect an observation from Disaster Memory and audit completeness & traceability."""
    record = memory_store.get_record(record_id, upload_dir=upload_dir)

    missing_information: list[str] = []
    conflicts_detected: list[str] = []

    has_coords = record.get("latitude") is not None and record.get("longitude") is not None
    has_source = bool(str(record.get("source") or "").strip())
    has_timestamp = bool(str(record.get("timestamp") or "").strip())
    desc = str(record.get("description") or "").strip()
    has_meaningful_desc = bool(
        desc and desc not in {
            "Field observation recorded without extended notes.",
            "User-submitted field observation.",
        }
    )
    has_image_ref = bool(record.get("stored_filename"))
    image_available = bool(record.get("image_available"))
    is_verified = record.get("verification_status") == "verified"

    if not has_meaningful_desc:
        missing_information.append("Detailed field description is absent or generic.")
    if not has_image_ref:
        missing_information.append("No photographic evidence attached to this record.")
    elif not image_available:
        missing_information.append(
            "Linked image file is missing from temporary storage (may have expired or been cleared)."
        )
    if not is_verified:
        missing_information.append(
            f"Human verification pending (current status: {record.get('verification_status')})."
        )

    now_utc = datetime.now(timezone.utc)
    parsed_ts = _parse_utc(str(record.get("timestamp") or ""))
    age_hours: float | None = None
    if parsed_ts is None:
        missing_information.append("Observation timestamp could not be parsed.")
    else:
        delta_hours = (now_utc - parsed_ts).total_seconds() / 3600.0
        if delta_hours < -0.25:
            conflicts_detected.append(
                "Observation timestamp is ahead of current UTC time; check device clock."
            )
        age_hours = round(max(0.0, delta_hours), 2)

    if has_coords and not is_within_odisha_bounds(float(record["latitude"]), float(record["longitude"])):
        conflicts_detected.append(
            "Coordinates fall outside the Odisha coastal pilot bounding box."
        )

    checks = [has_coords, has_source, has_timestamp, has_meaningful_desc, image_available]
    completeness_ratio = round(sum(1 for c in checks if c) / len(checks), 2)

    status = "completed_with_warnings" if (missing_information or conflicts_detected) else "completed"
    return {
        "agent_id": "evidence_intelligence",
        "agent_name": "Evidence Intelligence Agent",
        "mode": "rule_based_deterministic",
        "status": status,
        "summary": (
            f"Record {record['id']} ({record['evidence_category']}) retrieved from SQLite. "
            f"Completeness: {int(completeness_ratio * 100)}%, Verification: {record['verification_status']}."
        ),
        "record": record,
        "completeness_ratio": completeness_ratio,
        "age_hours": age_hours,
        "missing_information": missing_information,
        "conflicts_detected": conflicts_detected,
        "traceability": {
            "record_id": record["id"],
            "source": record["source"],
            "timestamp": record["timestamp"],
            "verification_status": record["verification_status"],
            "stored_filename": record.get("stored_filename"),
            "image_available": image_available,
        },
    }
