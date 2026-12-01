"""Response Planning Agent — transparent evidence-based priority scoring & recommendations."""

from __future__ import annotations

from typing import Any

DEFAULT_PRIORITY_WEIGHTS: dict[str, float] = {
    "evidence_completeness": 20.0,
    "verification_status": 20.0,
    "report_recency": 20.0,
    "nearby_observations": 20.0,
    "reported_infrastructure_impact": 20.0,
}

_CATEGORY_IMPACT_RATIO: dict[str, float] = {
    "blocked_roads": 1.0,
    "infrastructure_damage": 1.0,
    "flood_observations": 0.8,
    "cyclone_damage": 0.8,
    "emergency_facilities": 0.35,
}


def normalize_priority_weights(custom_weights: dict[str, Any] | None) -> dict[str, float]:
    """Validate and normalize configurable priority weights to sum to 100.0."""
    raw = dict(DEFAULT_PRIORITY_WEIGHTS)
    if isinstance(custom_weights, dict):
        for key in DEFAULT_PRIORITY_WEIGHTS:
            if key in custom_weights:
                try:
                    val = float(custom_weights[key])
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Weight '{key}' must be numeric.") from exc
                if val < 0 or val > 100:
                    raise ValueError(f"Weight '{key}' must be between 0 and 100.")
                raw[key] = val

    total = sum(raw.values())
    if total <= 0:
        raise ValueError("At least one priority weight must be positive.")

    return {k: round((v / total) * 100.0, 2) for k, v in raw.items()}


def _recency_ratio(age_hours: float | None) -> tuple[float, str]:
    if age_hours is None:
        return 0.25, "Timestamp missing or unparseable; conservative recency weight applied."
    if age_hours <= 6.0:
        return 1.0, f"Reported {age_hours} h ago (<= 6 hours)."
    if age_hours <= 24.0:
        return 0.75, f"Reported {age_hours} h ago (<= 24 hours)."
    if age_hours <= 72.0:
        return 0.45, f"Reported {age_hours} h ago (<= 72 hours)."
    return 0.2, f"Reported {age_hours} h ago (> 72 hours)."


def run_response_planning_agent(
    evidence_out: dict[str, Any],
    geo_out: dict[str, Any],
    image_out: dict[str, Any],
    memory_out: dict[str, Any],
    weights: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute transparent rule-based priority score and explainable responder recommendations."""
    norm_weights = normalize_priority_weights(weights)
    record = evidence_out["record"]
    ver_status = record["verification_status"]
    is_verified = ver_status == "verified"

    # 1. Evidence completeness
    comp_ratio = float(evidence_out.get("completeness_ratio", 0.0))
    comp_points = round(comp_ratio * norm_weights["evidence_completeness"], 1)

    # 2. Report verification status (unverified reports are NEVER equated to confirmed emergencies)
    if is_verified:
        ver_ratio = 1.0
        ver_reason = "Human responder verified this observation."
    elif ver_status == "flagged":
        ver_ratio = 0.1
        ver_reason = "Observation flagged for recheck; minimal verification score assigned."
    else:
        ver_ratio = 0.2
        ver_reason = "Observation is unverified; cannot be treated as a confirmed emergency."
    ver_points = round(ver_ratio * norm_weights["verification_status"], 1)

    # 3. Report recency
    rec_ratio, rec_reason = _recency_ratio(evidence_out.get("age_hours"))
    rec_points = round(rec_ratio * norm_weights["report_recency"], 1)

    # 4. Nearby observations corroboration
    nearby_count = int(geo_out.get("nearby_reports_count", 0))
    if nearby_count >= 3:
        near_ratio = 1.0
    elif nearby_count >= 1:
        near_ratio = 0.6
    else:
        near_ratio = 0.2
    near_points = round(near_ratio * norm_weights["nearby_observations"], 1)

    # 5. Reported infrastructure impact (dampened when unverified)
    cat = record["evidence_category"]
    base_impact = _CATEGORY_IMPACT_RATIO.get(cat, 0.5)
    impact_ratio = base_impact if is_verified else round(base_impact * 0.65, 2)
    impact_points = round(impact_ratio * norm_weights["reported_infrastructure_impact"], 1)

    raw_score = round(
        min(100.0, comp_points + ver_points + rec_points + near_points + impact_points),
        1,
    )

    # Cap unverified reports below confirmed critical threshold so human verification stays mandatory.
    if not is_verified and raw_score > 74.0:
        priority_score = 74.0
        cap_note = "Score capped at 74.0 because observation is not human-verified."
    else:
        priority_score = raw_score
        cap_note = None

    if priority_score >= 70.0:
        priority_category = (
            "High — Urgent Dispatch Assessment"
            if is_verified
            else "High (Provisional) — Urgent Human Verification Needed"
        )
    elif priority_score >= 45.0:
        priority_category = (
            "Moderate — Scheduled Field Assessment"
            if is_verified
            else "Moderate (Provisional) — Field Verification Recommended"
        )
    else:
        priority_category = "Low — Monitor & Await Corroboration"

    factors = [
        {
            "factor": "evidence_completeness",
            "label": "Evidence Completeness",
            "weight_percent": norm_weights["evidence_completeness"],
            "points_awarded": comp_points,
            "reason": f"{int(comp_ratio * 100)}% of expected evidence fields/media present.",
        },
        {
            "factor": "verification_status",
            "label": "Verification Status",
            "weight_percent": norm_weights["verification_status"],
            "points_awarded": ver_points,
            "reason": ver_reason,
        },
        {
            "factor": "report_recency",
            "label": "Report Recency",
            "weight_percent": norm_weights["report_recency"],
            "points_awarded": rec_points,
            "reason": rec_reason,
        },
        {
            "factor": "nearby_observations",
            "label": "Nearby Observations",
            "weight_percent": norm_weights["nearby_observations"],
            "points_awarded": near_points,
            "reason": f"{nearby_count} nearby observation(s) found within proximity threshold.",
        },
        {
            "factor": "reported_infrastructure_impact",
            "label": "Reported Infrastructure Impact",
            "weight_percent": norm_weights["reported_infrastructure_impact"],
            "points_awarded": impact_points,
            "reason": (
                f"Category '{cat}' impact weight applied"
                + (" (human-verified)." if is_verified else " (discounted pending human verification).")
            ),
        },
    ]

    recommendations: list[dict[str, Any]] = []
    if not is_verified:
        recommendations.append(
            {
                "action": "Perform Human Verification Before Dispatch",
                "priority": "Immediate",
                "reason": (
                    f"Record {record['id']} is currently '{ver_status}'. Unverified reports must be "
                    "confirmed by field staff or local authorities before emergency resource allocation."
                ),
                "source_agents": ["Evidence Intelligence Agent", "Response Planning Agent"],
            }
        )

    if cat in {"blocked_roads", "infrastructure_damage"}:
        recommendations.append(
            {
                "action": "Verify Corridor Passability & Route Alternatives",
                "priority": "High" if is_verified else "Verification Required",
                "reason": (
                    f"Report indicates '{cat}' in {geo_out['district']['name']}. Confirm ground road "
                    "status because OSRM shortest routes are not safety-verified."
                ),
                "source_agents": ["Geographic Intelligence Agent", "Response Planning Agent"],
            }
        )

    if image_out["status"] in {"skipped_no_image", "unavailable_missing_image", "error_invalid_image"}:
        recommendations.append(
            {
                "action": "Request Ground Photographic Evidence",
                "priority": "Medium",
                "reason": f"Image Analysis Agent status is '{image_out['status']}'.",
                "source_agents": ["Evidence Intelligence Agent", "Image Analysis Agent"],
            }
        )
    elif image_out.get("measurements"):
        sharp = image_out["measurements"]["sharpness"]["laplacian_variance"]
        bright = image_out["measurements"]["brightness"]["percent"]
        if sharp < 60.0 or bright < 25.0:
            recommendations.append(
                {
                    "action": "Capture Clearer / Better-Lit Follow-Up Photo",
                    "priority": "Medium",
                    "reason": (
                        f"Current image has brightness {bright}% and sharpness variance {sharp}, "
                        "which may limit human visual inspection."
                    ),
                    "source_agents": ["Image Analysis Agent"],
                }
            )

    if memory_out.get("conflicts_detected") or geo_out.get("conflicts_detected"):
        recommendations.append(
            {
                "action": "Reconcile Conflicting Nearby Reports",
                "priority": "High",
                "reason": "Nearby observations show differing categories or mixed verification states.",
                "source_agents": ["Geographic Intelligence Agent", "Disaster Memory Agent"],
            }
        )

    if not recommendations:
        recommendations.append(
            {
                "action": "Continue Scheduled Monitoring in Disaster Memory",
                "priority": "Routine",
                "reason": "Observation is verified with consistent context and no immediate conflicts.",
                "source_agents": ["Disaster Memory Agent", "Response Planning Agent"],
            }
        )

    missing_info = list(dict.fromkeys(evidence_out.get("missing_information", [])))
    confidence_limitations = [
        "Explainable rule-based scoring only; no autonomous AI model or casualty/damage estimator is connected.",
        "No object detection or automated flood/structural damage classifier is active.",
    ]
    if cap_note:
        confidence_limitations.append(cap_note)
    confidence_limitations.extend(geo_out.get("limitations", []))

    return {
        "agent_id": "response_planning",
        "agent_name": "Response Planning Agent",
        "mode": "rule_based_deterministic",
        "status": "completed",
        "summary": (
            f"Computed explainable priority score {priority_score}/100 ({priority_category}) "
            f"with {len(recommendations)} recommendation(s)."
        ),
        "priority_assessment": {
            "priority_score": priority_score,
            "raw_weighted_score": raw_score,
            "priority_category": priority_category,
            "human_verified": is_verified,
            "weights_used": norm_weights,
            "factors": factors,
        },
        "recommendations": recommendations,
        "missing_information": missing_info,
        "confidence_limitations": list(dict.fromkeys(confidence_limitations)),
    }
