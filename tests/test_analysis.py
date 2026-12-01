"""Automated tests for RESQ-TRACE AI image signal analysis and /api/analyze endpoint."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app import create_app
from services.analysis_service import ImageAnalysisError, analyze_pil_image, analyze_staged_image


@pytest.fixture()
def client(tmp_path: Path):
    """Create a Flask test client backed by an isolated temporary upload directory."""
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    with app.test_client() as test_client:
        yield test_client, tmp_path


def _to_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_analyze_pil_image_brightness_and_dominant_color() -> None:
    dark_img = Image.new("RGB", (80, 60), color=(12, 16, 24))
    dark_result = analyze_pil_image(dark_img, image_format="PNG", size_bytes=1234)
    dark_m = dark_result["measurements"]

    assert dark_result["detection_model_connected"] is False
    assert dark_m["dimensions"]["width"] == 80
    assert dark_m["dimensions"]["height"] == 60
    assert dark_m["dimensions"]["format"] == "PNG"
    assert dark_m["brightness"]["rating"] == "Low Light / Dark"
    assert dark_m["brightness"]["percent"] < 15.0
    assert dark_m["contrast"]["stddev_luminance"] == 0.0
    assert dark_m["edge_density"]["edge_pixel_percent"] == 0.0

    bright_amber = Image.new("RGB", (80, 60), color=(250, 235, 180))
    bright_result = analyze_pil_image(bright_amber, image_format="JPEG", size_bytes=2000)
    bright_m = bright_result["measurements"]

    assert bright_m["brightness"]["rating"] == "Bright / High Exposure"
    assert bright_m["brightness"]["percent"] > 80.0
    colors = bright_m["dominant_colors"]["colors"]
    assert len(colors) >= 1
    assert colors[0]["percent"] == 100.0
    assert colors[0]["hex"] == "#FAEBB4"


def test_analyze_pil_image_sharpness_and_edge_density_distinguish_blur() -> None:
    sharp = Image.new("RGB", (200, 200), color=(15, 25, 45))
    draw = ImageDraw.Draw(sharp)
    for step in range(10, 190, 24):
        draw.rectangle([step, step, step + 14, step + 14], fill=(245, 158, 11))
    blurry = sharp.filter(ImageFilter.GaussianBlur(radius=4))

    sharp_m = analyze_pil_image(sharp, image_format="PNG")["measurements"]
    blurry_m = analyze_pil_image(blurry, image_format="PNG")["measurements"]

    assert sharp_m["sharpness"]["laplacian_variance"] > blurry_m["sharpness"]["laplacian_variance"]
    assert sharp_m["contrast"]["stddev_luminance"] > blurry_m["contrast"]["stddev_luminance"]
    assert sharp_m["edge_density"]["edge_pixel_percent"] > 0.0


def test_analyze_staged_image_rejects_corrupted_file(tmp_path: Path) -> None:
    bad_name = f"{'b' * 32}.png"
    (tmp_path / bad_name).write_bytes(b"corrupted binary content")

    with pytest.raises(ImageAnalysisError) as exc_info:
        analyze_staged_image(
            upload_dir=tmp_path,
            filename=bad_name,
            allowed_formats=frozenset({"JPEG", "PNG"}),
        )
    assert exc_info.value.status_code == 400


def test_upload_to_analyze_endpoint_workflow(client) -> None:
    test_client, _ = client

    img = Image.new("RGB", (160, 120), color=(10, 28, 56))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 140, 100], fill=(245, 158, 11))
    img_bytes = _to_bytes(img, fmt="PNG")

    upload_resp = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(img_bytes), "evidence.png")},
        content_type="multipart/form-data",
    )
    assert upload_resp.status_code == 201
    stored_filename = upload_resp.get_json()["stored_filename"]

    analyze_resp = test_client.post(
        "/api/analyze",
        json={"stored_filename": stored_filename},
    )
    assert analyze_resp.status_code == 200
    payload = analyze_resp.get_json()

    assert payload["ok"] is True
    assert payload["stored_filename"] == stored_filename
    assert payload["detection_model_connected"] is False
    assert payload["analysis_type"] == "pixel_signal_metrics"

    measurements = payload["measurements"]
    for key in ("dimensions", "brightness", "contrast", "sharpness", "edge_density", "dominant_colors"):
        assert key in measurements
        assert "meaning" in measurements[key]
        assert "limitation" in measurements[key]

    notice = payload["epistemic_notice"]
    assert "NOT detected buildings, roads, floodwater" in notice["not_detected"]
    assert "Human verification" in notice["human_verification_required"]


def test_analyze_endpoint_error_and_security_handling(client) -> None:
    test_client, _ = client

    no_json = test_client.post("/api/analyze", data="not json")
    assert no_json.status_code == 400
    assert no_json.get_json()["ok"] is False

    missing_key = test_client.post("/api/analyze", json={})
    assert missing_key.status_code == 400

    traversal = test_client.post("/api/analyze", json={"stored_filename": "../../etc/passwd"})
    assert traversal.status_code == 400
    assert traversal.get_json()["ok"] is False

    not_found = test_client.post("/api/analyze", json={"stored_filename": f"{'c' * 32}.jpg"})
    assert not_found.status_code == 404
    assert not_found.get_json()["ok"] is False


def test_dashboard_contains_analysis_action_and_verification_notice(client) -> None:
    test_client, _ = client
    html = test_client.get("/").get_data(as_text=True)
    assert "Analyse Image" in html
    assert "Human Verification Required" in html
    assert "Measured Properties vs. Disaster Conclusions" in html
