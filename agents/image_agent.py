"""Image Analysis Agent — wraps Pillow signal metrics without claiming object detection."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from services.analysis_service import analyze_pil_image
from services.image_service import resolve_safe_upload_path


def run_image_analysis_agent(
    record: dict[str, Any],
    upload_dir: str | Path,
    max_pixels: int = 25_000_000,
) -> dict[str, Any]:
    """Run Pillow signal analysis on an observation's staged image if available."""
    stored_filename = record.get("stored_filename")
    if not stored_filename:
        return {
            "agent_id": "image_analysis",
            "agent_name": "Image Analysis Agent",
            "mode": "rule_based_deterministic",
            "status": "skipped_no_image",
            "summary": "No image is linked to this evidence record; visual signal analysis skipped.",
            "object_detection_connected": False,
            "measurements": None,
            "interpretations": [
                "No photographic evidence available for signal inspection."
            ],
            "limitations": [
                "No object detection or damage classification model is connected."
            ],
        }

    try:
        file_path = resolve_safe_upload_path(upload_dir, stored_filename)
    except (ValueError, FileNotFoundError):
        return {
            "agent_id": "image_analysis",
            "agent_name": "Image Analysis Agent",
            "mode": "rule_based_deterministic",
            "status": "unavailable_missing_image",
            "summary": (
                "Linked image is missing from temporary storage (may have expired or been deleted)."
            ),
            "object_detection_connected": False,
            "measurements": None,
            "interpretations": [
                "Image file unavailable for Pillow signal verification."
            ],
            "limitations": [
                "Temporary image file missing; human field re-upload required if visual verification is needed.",
                "No object detection or damage classification model is connected.",
            ],
        }

    previous_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        raw_bytes = file_path.read_bytes()
        size_bytes = len(raw_bytes)
        with Image.open(BytesIO(raw_bytes)) as probe:
            fmt = (probe.format or "").upper()
            probe.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            img.load()
            orientation = img.getexif().get(274, 1)
            oriented = ImageOps.exif_transpose(img) if orientation != 1 else img
            analysis = analyze_pil_image(oriented, image_format=fmt, size_bytes=size_bytes)
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return {
            "agent_id": "image_analysis",
            "agent_name": "Image Analysis Agent",
            "mode": "rule_based_deterministic",
            "status": "error_invalid_image",
            "summary": "Linked image could not be decoded safely by Pillow.",
            "object_detection_connected": False,
            "measurements": None,
            "interpretations": ["Image failed structural verification."],
            "limitations": ["No object detection or damage classification model is connected."],
        }
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max

    m = analysis["measurements"]
    interpretations = [
        f"Resolution: {m['dimensions']['width']}x{m['dimensions']['height']} ({m['dimensions']['format']}).",
        f"Brightness: {m['brightness']['percent']}% ({m['brightness']['rating']}).",
        f"Contrast: stddev {m['contrast']['stddev_luminance']} ({m['contrast']['rating']}).",
        f"Sharpness: Laplacian variance {m['sharpness']['laplacian_variance']} ({m['sharpness']['rating']}).",
        f"Edge density: {m['edge_density']['edge_pixel_percent']}% ({m['edge_density']['rating']}).",
    ]
    if m["brightness"]["percent"] < 25.0:
        interpretations.append(
            "Low-light exposure may obscure visual details for human reviewers."
        )
    if m["sharpness"]["laplacian_variance"] < 60.0:
        interpretations.append(
            "Low focus sharpness detected; request a clearer photo if visual detail is critical."
        )

    return {
        "agent_id": "image_analysis",
        "agent_name": "Image Analysis Agent",
        "mode": "rule_based_deterministic",
        "status": "completed",
        "summary": (
            f"Measured {m['dimensions']['format']} signal properties: "
            f"{m['brightness']['rating']}, {m['contrast']['rating']}, {m['sharpness']['rating']}."
        ),
        "object_detection_connected": False,
        "measurements": m,
        "interpretations": interpretations,
        "limitations": [
            analysis["epistemic_notice"]["not_detected"],
            analysis["epistemic_notice"]["human_verification_required"],
        ],
    }
