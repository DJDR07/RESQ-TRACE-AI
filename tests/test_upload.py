"""Automated tests for RESQ-TRACE AI image validation, security, and health endpoints."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from app import create_app


@pytest.fixture()
def client(tmp_path: Path):
    """Create a Flask test client backed by an isolated temporary upload directory."""
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    with app.test_client() as test_client:
        yield test_client, tmp_path


def _make_image_bytes(image_format: str, size: tuple[int, int] = (64, 48)) -> bytes:
    """Generate a genuine in-memory image using Pillow."""
    buffer = BytesIO()
    mode = "RGB" if image_format in {"JPEG", "PNG"} else "P"
    img = Image.new(mode, size, color=(20, 60, 120) if mode == "RGB" else 1)
    img.save(buffer, format=image_format)
    return buffer.getvalue()


def test_health_endpoint_returns_healthy(client) -> None:
    test_client, _ = client
    response = test_client.get("/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "RESQ-TRACE AI"
    assert payload["checks"]["temp_storage"] == "ok"
    assert payload["checks"]["pillow_validator"] == "ok"
    assert payload["checks"]["ai_vision_model"] == "not_connected"


def test_index_page_renders_accessible_dashboard(client) -> None:
    test_client, _ = client
    response = test_client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)

    assert "RESQ-TRACE AI" in html
    assert "Mission Control" in html
    assert "AI Vision Lab" in html
    assert "Geospatial Intelligence" in html
    assert "Agent Command Centre" in html
    assert "Disaster Memory" in html
    assert "Guided End-to-End Evaluation Walkthrough" in html
    assert 'href="#main-content"' in html
    assert "<aside" in html
    assert "<main" in html

    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert "geolocation=(self)" in (response.headers.get("Permissions-Policy") or "")
    health_resp = test_client.get("/health")
    assert health_resp.headers.get("Cache-Control") == "no-store"


def test_upload_valid_png_preview_and_delete(client) -> None:
    test_client, upload_dir = client
    png_bytes = _make_image_bytes("PNG", size=(120, 80))

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(png_bytes), "flood_scene.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["format"] == "PNG"
    assert payload["mime_type"] == "image/png"
    assert payload["width"] == 120
    assert payload["height"] == 80
    assert payload["size_bytes"] == len(png_bytes)
    assert payload["analysis_status"] == "pending_model_connection"
    assert re.fullmatch(r"[a-f0-9]{32}\.png", payload["stored_filename"])

    stored_path = upload_dir / payload["stored_filename"]
    assert stored_path.is_file()

    preview_response = test_client.get(payload["preview_url"])
    assert preview_response.status_code == 200
    assert preview_response.data == png_bytes

    delete_response = test_client.delete(payload["preview_url"])
    assert delete_response.status_code == 200
    assert not stored_path.exists()

    after_delete = test_client.get(payload["preview_url"])
    assert after_delete.status_code == 404


def test_upload_valid_jpeg_randomizes_adversarial_filename(client) -> None:
    test_client, upload_dir = client
    jpg_bytes = _make_image_bytes("JPEG", size=(96, 64))

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(jpg_bytes), "../../etc/passwd.jpg")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["format"] == "JPEG"
    assert payload["mime_type"] == "image/jpeg"
    assert re.fullmatch(r"[a-f0-9]{32}\.jpg", payload["stored_filename"])
    assert "passwd" not in payload["stored_filename"]
    assert (upload_dir / payload["stored_filename"]).is_file()


def test_reject_missing_or_empty_file(client) -> None:
    test_client, _ = client

    missing_resp = test_client.post("/api/upload", data={}, content_type="multipart/form-data")
    assert missing_resp.status_code == 400
    assert missing_resp.get_json()["ok"] is False

    empty_resp = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(b""), "empty.png")},
        content_type="multipart/form-data",
    )
    assert empty_resp.status_code == 400
    assert empty_resp.get_json()["ok"] is False


def test_reject_fake_image_disguised_as_jpg(client) -> None:
    test_client, upload_dir = client
    fake_bytes = b"<script>alert('xss')</script> not a real jpeg"

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(fake_bytes), "malicious.jpg")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    payload = response.get_json()
    assert payload["ok"] is False
    assert "valid JPG or PNG" in payload["error"]
    assert list(upload_dir.iterdir()) == []


def test_reject_unsupported_format_gif_disguised_as_png(client) -> None:
    test_client, upload_dir = client
    gif_bytes = _make_image_bytes("GIF", size=(32, 32))

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(gif_bytes), "disguised.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    payload = response.get_json()
    assert payload["ok"] is False
    assert "Only valid JPG and PNG" in payload["error"]
    assert list(upload_dir.iterdir()) == []


def test_reject_corrupted_truncated_png(client) -> None:
    test_client, upload_dir = client
    png_bytes = _make_image_bytes("PNG", size=(100, 100))
    truncated = png_bytes[: len(png_bytes) // 2]

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(truncated), "broken.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.get_json()["ok"] is False
    assert list(upload_dir.iterdir()) == []


def test_reject_oversized_payload_over_5mb(client) -> None:
    test_client, upload_dir = client
    oversized = b"\x89PNG\r\n\x1a\n" + (b"0" * (5 * 1024 * 1024 + 1024))

    response = test_client.post(
        "/api/upload",
        data={"image": (BytesIO(oversized), "too_big.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 413
    payload = response.get_json()
    assert payload["ok"] is False
    assert "5 MB" in payload["error"]
    assert list(upload_dir.iterdir()) == []


def test_block_path_traversal_on_preview_and_delete(client) -> None:
    test_client, _ = client

    for bad_path in (
        "/api/uploads/../../etc/passwd",
        "/api/uploads/..%2f..%2fconfig.py",
        "/api/uploads/..%5c..%5capp.py",
        "/api/uploads/arbitrary_name.png",
    ):
        resp = test_client.get(bad_path)
        assert resp.status_code in (400, 404)
        if resp.is_json:
            assert resp.get_json()["ok"] is False

        del_resp = test_client.delete(bad_path)
        assert del_resp.status_code in (400, 404)

    missing_valid_id = f"/api/uploads/{'a' * 32}.png"
    assert test_client.get(missing_valid_id).status_code == 404
