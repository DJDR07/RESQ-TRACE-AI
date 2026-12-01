"""Central multi-agent orchestration and report-export service for RESQ-TRACE AI."""

from __future__ import annotations

import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.evidence_agent import run_evidence_intelligence_agent
from agents.geo_agent import run_geographic_intelligence_agent
from agents.image_agent import run_image_analysis_agent
from agents.memory_agent import run_disaster_memory_agent
from agents.planning_agent import run_response_planning_agent
from services.map_service import GeoEvidenceStore
from services.memory_service import DisasterMemoryStore, MemoryServiceError


class OrchestrationError(Exception):
    """Raised when multi-agent assessment execution or export fails."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _timed_call(fn, *args, **kwargs) -> tuple[dict[str, Any], float]:
    start = time.perf_counter()
    res = fn(*args, **kwargs)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    res["duration_ms"] = elapsed_ms
    return res, elapsed_ms


def run_multi_agent_assessment(
    record_id: str,
    memory_store: DisasterMemoryStore,
    geo_store: GeoEvidenceStore,
    upload_dir: str | Path,
    proximity_meters: float = 500.0,
    max_pixels: int = 25_000_000,
    weights: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the 5 explainable rule-based agents in sequence and persist the run."""
    if not isinstance(record_id, str) or not record_id.strip():
        raise OrchestrationError("A valid evidence record_id is required.", status_code=400)

    try:
        evidence_out, _ = _timed_call(
            run_evidence_intelligence_agent,
            memory_store=memory_store,
            record_id=record_id.strip(),
            upload_dir=upload_dir,
        )
    except MemoryServiceError as exc:
        raise OrchestrationError(exc.message, status_code=exc.status_code) from exc

    record = evidence_out["record"]

    geo_out, _ = _timed_call(
        run_geographic_intelligence_agent,
        record=record,
        memory_store=memory_store,
        geo_store=geo_store,
        upload_dir=upload_dir,
        proximity_meters=proximity_meters,
    )
    shared_nearby_records = geo_out.pop("_nearby_records_cache", None)

    image_out, _ = _timed_call(
        run_image_analysis_agent,
        record=record,
        upload_dir=upload_dir,
        max_pixels=max_pixels,
    )

    memory_out, _ = _timed_call(
        run_disaster_memory_agent,
        record=record,
        memory_store=memory_store,
        upload_dir=upload_dir,
        proximity_meters=proximity_meters,
        max_pixels=max_pixels,
        nearby_records=shared_nearby_records,
        precomputed_image_metrics=image_out.get("measurements"),
    )

    try:
        planning_out, _ = _timed_call(
            run_response_planning_agent,
            evidence_out=evidence_out,
            geo_out=geo_out,
            image_out=image_out,
            memory_out=memory_out,
            weights=weights,
        )
    except ValueError as exc:
        raise OrchestrationError(str(exc), status_code=400) from exc

    run_id = f"RUN-{secrets.token_hex(4).upper()}"
    executed_at = datetime.now(timezone.utc).isoformat()

    assessment: dict[str, Any] = {
        "run_id": run_id,
        "record_id": record["id"],
        "executed_at_utc": executed_at,
        "system_classification": "Explainable Rule-Based Multi-Agent Decision Support (Not Autonomous AI)",
        "autonomous_ai_connected": False,
        "incident_overview": {
            "id": record["id"],
            "title": record["title"],
            "district_id": record["district_id"],
            "district_name": record["district_name"],
            "evidence_category": record["evidence_category"],
            "latitude": record["latitude"],
            "longitude": record["longitude"],
            "timestamp": record["timestamp"],
            "source": record["source"],
            "verification_status": record["verification_status"],
            "image_available": record["image_available"],
        },
        "agents": [evidence_out, geo_out, image_out, memory_out, planning_out],
        "priority_assessment": planning_out["priority_assessment"],
        "recommendations": planning_out["recommendations"],
        "missing_information": planning_out["missing_information"],
        "confidence_limitations": planning_out["confidence_limitations"],
        "evidence_traceability": {
            "primary_record": evidence_out["traceability"],
            "nearby_user_reports": geo_out["nearby_reports"],
            "osm_facilities_count": len(geo_out["osm_facilities"]),
            "simulated_demo_facilities_count": len(geo_out["simulated_demo_facilities"]),
            "memory_reference_record_id": memory_out["reference_record_id"],
        },
    }

    memory_store.save_agent_run(assessment)
    return assessment


def format_assessment_markdown(assessment: dict[str, Any]) -> str:
    """Render an exportable Markdown incident assessment report."""
    ov = assessment["incident_overview"]
    pa = assessment["priority_assessment"]
    lines = [
        f"# RESQ-TRACE AI — Incident Assessment Report ({assessment['run_id']})",
        "",
        f"- **Classification:** {assessment['system_classification']}",
        f"- **Generated At (UTC):** {assessment['executed_at_utc']}",
        f"- **Record ID:** {ov['id']}",
        f"- **Title:** {ov['title']}",
        f"- **District:** {ov['district_name']} ({ov['latitude']}, {ov['longitude']})",
        f"- **Category:** {ov['evidence_category']}",
        f"- **Source:** {ov['source']}",
        f"- **Timestamp:** {ov['timestamp']}",
        f"- **Verification Status:** {ov['verification_status']}",
        "",
        "## Priority Assessment",
        f"- **Priority Score:** {pa['priority_score']} / 100",
        f"- **Priority Category:** {pa['priority_category']}",
        f"- **Human Verified:** {'Yes' if pa['human_verified'] else 'No (Provisional)'}",
        "",
        "### Scoring Factors",
    ]
    for f in pa["factors"]:
        lines.append(
            f"- **{f['label']}** (Weight {f['weight_percent']}%): **{f['points_awarded']} pts** — {f['reason']}"
        )

    lines.extend(["", "## Agent Execution Summary"])
    for ag in assessment["agents"]:
        lines.append(f"- **{ag['agent_name']}** [{ag['status']}, {ag.get('duration_ms', 0)} ms]: {ag['summary']}")

    lines.extend(["", "## Recommendations"])
    for rec in assessment["recommendations"]:
        lines.append(f"- **[{rec['priority']}] {rec['action']}**: {rec['reason']}")

    lines.extend(["", "## Missing Information"])
    if assessment["missing_information"]:
        for item in assessment["missing_information"]:
            lines.append(f"- {item}")
    else:
        lines.append("- None identified.")

    lines.extend(["", "## Confidence Limitations"])
    for lim in assessment["confidence_limitations"]:
        lines.append(f"- {lim}")

    lines.append("")
    return "\n".join(lines)
