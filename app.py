"""RESQ-TRACE AI — Evidence-Driven Disaster Intelligence Flask Application."""

from __future__ import annotations

import os
import re
import secrets
import tempfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request, send_file, url_for
from PIL import Image
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from agents.geo_agent import summarize_district_geospatial_state
from config import CONFIG_MAP, Config
from services.analysis_service import ImageAnalysisError, analyze_staged_image
from services.image_service import (
    FORMAT_TO_MIME,
    ImageValidationError,
    delete_staged_upload,
    ensure_upload_dir,
    resolve_safe_upload_path,
    validate_and_store_image,
)
from services.location_service import LocationValidationError, normalize_location_submission
from services.map_service import (
    EvidenceValidationError,
    GeoEvidenceStore,
    get_district,
    list_districts_payload,
)
from services.memory_service import (
    DisasterMemoryStore,
    MemoryServiceError,
    compare_memory_images,
)
from services.orchestration_service import (
    OrchestrationError,
    format_assessment_markdown,
    run_multi_agent_assessment,
)
from services.routing_service import RoutingServiceError, calculate_osrm_route

SIDEBAR_MODULES: list[dict[str, Any]] = [
    {
        "id": "mission-control",
        "label": "Mission Control",
        "short_code": "MC-01",
        "status": "Operational",
        "status_kind": "operational",
        "description": "System readiness overview, active pipeline checks, and evidence staging.",
    },
    {
        "id": "ai-vision-lab",
        "label": "AI Vision Lab",
        "short_code": "VL-02",
        "status": "Signal Analysis Ready · Detection Pending",
        "status_kind": "partial",
        "description": "Validated JPG/PNG intake, preview, and pixel signal analysis. Object detection not connected.",
    },
    {
        "id": "geospatial-intelligence",
        "label": "Geospatial Intelligence",
        "short_code": "GI-03",
        "status": "Odisha Pilot Active",
        "status_kind": "operational",
        "description": "Odisha coastal map, NavIC-ready location, evidence layers, and OSRM routing.",
    },
    {
        "id": "agent-command-centre",
        "label": "Agent Command Centre",
        "short_code": "AC-04",
        "status": "Rule-Based Agents Active",
        "status_kind": "operational",
        "description": "Explainable 5-agent rule-based decision support (not autonomous AI).",
    },
    {
        "id": "disaster-memory",
        "label": "Disaster Memory",
        "short_code": "DM-05",
        "status": "SQLite Memory Active",
        "status_kind": "operational",
        "description": "Persistent SQLite timeline, proximity clusters, and preliminary image comparison.",
    },
]


def _check_storage_writable(upload_dir: str | Path) -> bool:
    """Verify that temporary upload storage exists and is writable."""
    try:
        resolved = ensure_upload_dir(upload_dir)
        with tempfile.NamedTemporaryFile(dir=resolved, prefix=".health_", delete=True) as probe:
            probe.write(b"ok")
            probe.flush()
        return True
    except OSError:
        return False


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for RESQ-TRACE AI."""
    selected = config_name or os.environ.get("FLASK_ENV", "production")
    config_cls: type[Config] = CONFIG_MAP.get(selected, Config)

    application = Flask(__name__)
    application.config.from_object(config_cls)
    ensure_upload_dir(application.config["UPLOAD_FOLDER"])
    if selected == "testing" and not os.environ.get("DISASTER_MEMORY_DB_PATH"):
        test_db_dir = Path(tempfile.gettempdir()) / "resq_trace_test_dbs"
        test_db_dir.mkdir(parents=True, exist_ok=True)
        application.config["DISASTER_MEMORY_DB_PATH"] = str(
            test_db_dir / f"memory_{secrets.token_hex(6)}.db"
        )

    geo_store = GeoEvidenceStore()
    application.extensions["geo_store"] = geo_store

    def _get_memory_store() -> DisasterMemoryStore:
        db_path = Path(application.config["DISASTER_MEMORY_DB_PATH"])
        cached = application.extensions.get("memory_store")
        if cached is None or cached.db_path != db_path:
            cached = DisasterMemoryStore(db_path)
            application.extensions["memory_store"] = cached
        return cached

    _get_memory_store()

    @application.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(self), camera=(), microphone=()",
        )
        if request.path.startswith("/api/") or request.path == "/health":
            response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault(
            "Content-Security-Policy",
            (
                "default-src 'self'; "
                "img-src 'self' data: blob: https://*.tile.openstreetmap.org https://unpkg.com; "
                "style-src 'self' https://unpkg.com; "
                "script-src 'self' https://unpkg.com; "
                "connect-src 'self'; "
                "font-src 'self'; "
                "object-src 'none'; "
                "base-uri 'self'; "
                "frame-ancestors 'none'"
            ),
        )
        return response

    @application.get("/")
    def index() -> str:
        """Render the RESQ-TRACE AI disaster-management dashboard."""
        max_mb = application.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template(
            "index.html",
            app_name=application.config["APP_NAME"],
            app_version=application.config["APP_VERSION"],
            modules=SIDEBAR_MODULES,
            max_upload_mb=max_mb,
        )

    @application.get("/favicon.ico")
    def favicon() -> tuple[str, int]:
        """Return empty 204 so browser favicon probes do not trigger 404 page renders."""
        return "", 204

    @application.get("/health")
    def health() -> tuple[Response, int]:
        """Return genuine service readiness and dependency health."""
        storage_ok = _check_storage_writable(application.config["UPLOAD_FOLDER"])
        pillow_ok = hasattr(Image, "open")
        try:
            memory_db_ok = _get_memory_store().check_health()
        except MemoryServiceError:
            memory_db_ok = False
        healthy = storage_ok and pillow_ok and memory_db_ok

        payload = {
            "status": "healthy" if healthy else "degraded",
            "service": application.config["APP_NAME"],
            "version": application.config["APP_VERSION"],
            "environment": application.config["ENVIRONMENT"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "checks": {
                "temp_storage": "ok" if storage_ok else "error",
                "pillow_validator": "ok" if pillow_ok else "error",
                "image_signal_analysis": "ok" if pillow_ok else "error",
                "geo_services": "ok",
                "disaster_memory_db": "ok" if memory_db_ok else "error",
                "agent_command_centre": "rule_based_ready",
                "ai_vision_model": "not_connected",
            },
        }
        return jsonify(payload), (200 if healthy else 503)

    @application.post("/api/upload")
    def upload_image() -> tuple[Response, int]:
        """Validate a JPG/PNG evidence image with Pillow and stage it safely."""
        uploaded_file = request.files.get("image")
        try:
            result = validate_and_store_image(
                file_storage=uploaded_file,
                upload_dir=application.config["UPLOAD_FOLDER"],
                max_bytes=application.config["MAX_CONTENT_LENGTH"],
                allowed_formats=application.config["ALLOWED_IMAGE_FORMATS"],
                format_to_ext=application.config["FORMAT_TO_EXTENSION"],
                max_pixels=application.config["MAX_IMAGE_PIXELS"],
                ttl_seconds=application.config["TEMP_FILE_TTL_SECONDS"],
            )
        except ImageValidationError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        result["ok"] = True
        result["preview_url"] = url_for(
            "serve_uploaded_preview",
            filename=result["stored_filename"],
        )
        return jsonify(result), 201

    @application.get("/api/uploads/<path:filename>")
    def serve_uploaded_preview(filename: str) -> Response | tuple[Response, int]:
        """Serve a validated temporary image preview without exposing disk paths."""
        try:
            file_path = resolve_safe_upload_path(
                application.config["UPLOAD_FOLDER"],
                filename,
            )
        except ValueError:
            return jsonify({"ok": False, "error": "Invalid image identifier."}), 400
        except FileNotFoundError:
            return jsonify({"ok": False, "error": "Staged image not found."}), 404

        mime_type = (
            FORMAT_TO_MIME["PNG"]
            if file_path.suffix.lower() == ".png"
            else FORMAT_TO_MIME["JPEG"]
        )
        # Read into memory so the file descriptor closes immediately on Windows.
        payload = BytesIO(file_path.read_bytes())
        response = send_file(payload, mimetype=mime_type, conditional=False)
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.delete("/api/uploads/<path:filename>")
    def remove_uploaded_preview(filename: str) -> tuple[Response, int]:
        """Delete a staged temporary image."""
        try:
            delete_staged_upload(application.config["UPLOAD_FOLDER"], filename)
        except ValueError:
            return jsonify({"ok": False, "error": "Invalid image identifier."}), 400
        except FileNotFoundError:
            return jsonify({"ok": False, "error": "Staged image not found."}), 404

        return jsonify({"ok": True, "deleted": filename}), 200

    @application.post("/api/analyze")
    def analyze_image() -> tuple[Response, int]:
        """Run genuine Pillow signal analysis on a staged JPG/PNG image."""
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "JSON request body with stored_filename is required."}), 400

        stored_filename = body.get("stored_filename")
        if not isinstance(stored_filename, str) or not stored_filename.strip():
            return jsonify({"ok": False, "error": "Missing or invalid stored_filename."}), 400

        try:
            analysis = analyze_staged_image(
                upload_dir=application.config["UPLOAD_FOLDER"],
                filename=stored_filename.strip(),
                allowed_formats=application.config["ALLOWED_IMAGE_FORMATS"],
                max_pixels=application.config["MAX_IMAGE_PIXELS"],
            )
        except ImageAnalysisError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        analysis["ok"] = True
        return jsonify(analysis), 200

    def _parse_json_object(max_bytes: int = 32_768) -> dict[str, Any]:
        """Parse and size-bound a JSON request body safely."""
        if request.content_length is not None and request.content_length > max_bytes:
            raise ValueError("JSON request payload exceeds maximum allowed size.")
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ValueError("A valid JSON object request body is required.")
        return body

    @application.get("/api/geo/districts")
    def geo_districts() -> tuple[Response, int]:
        """Return Odisha pilot region metadata, boundary GeoJSON, and all 7 districts."""
        payload = list_districts_payload()
        payload["ok"] = True
        return jsonify(payload), 200

    @application.get("/api/geo/districts/<district_id>")
    def geo_select_district(district_id: str) -> tuple[Response, int]:
        """Return selected Odisha district boundary and aggregated record counts."""
        try:
            district = get_district(district_id)
            summary = summarize_district_geospatial_state(geo_store, district["id"])
        except EvidenceValidationError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "district": district, "summary": summary}), 200

    @application.get("/api/geo/location")
    def geo_get_location() -> tuple[Response, int]:
        """Return the most recently submitted location reading, if any."""
        return jsonify({"ok": True, "location": geo_store.get_latest_location()}), 200

    @application.post("/api/geo/location")
    def geo_submit_location() -> tuple[Response, int]:
        """Validate and normalize browser GNSS, manual pin, or future NavIC receiver input."""
        try:
            body = _parse_json_object()
            reading = normalize_location_submission(body)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except LocationValidationError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        reading_dict = reading.to_dict()
        geo_store.set_latest_location(reading_dict)
        return jsonify({"ok": True, "location": reading_dict}), 200

    def _merged_geo_evidence(
        district_param: str | None,
        include_demo: bool,
        category_filter: str | None = None,
    ) -> dict[str, Any]:
        """Combine in-memory geo records with SQLite-persisted Disaster Memory records efficiently."""
        data = geo_store.list_evidence(district_id=district_param, include_demo=include_demo)
        if category_filter:
            data["items"] = [i for i in data["items"] if i["evidence_type"] == category_filter]
        seen_ids = {item["id"] for item in data["items"]}
        persisted = _get_memory_store().list_records_for_geo(
            district_id=district_param,
            category=category_filter,
        )
        added = 0
        for rec in persisted:
            if rec["id"] in seen_ids:
                continue
            seen_ids.add(rec["id"])
            data["items"].insert(
                0,
                {
                    "id": rec["id"],
                    "district_id": rec["district_id"],
                    "title": rec["title"],
                    "description": rec["description"],
                    "evidence_type": rec["evidence_category"],
                    "location": {
                        "lat": rec["latitude"],
                        "lon": rec["longitude"],
                        "label": rec["location_label"],
                    },
                    "source": rec["source"],
                    "timestamp": rec["timestamp"],
                    "verification_status": rec["verification_status"],
                    "confidence": None,
                    "stored_filename": rec.get("stored_filename"),
                    "is_simulated": False,
                    "dataset_classification": "USER SUBMITTED (PERSISTED IN SQLITE)",
                },
            )
            added += 1
        data["user_records_count"] = int(data.get("user_records_count", 0)) + added
        return data

    @application.get("/api/geo/evidence")
    def geo_list_evidence() -> tuple[Response, int]:
        """Retrieve Odisha disaster evidence layers (user records + labeled demo markers)."""
        district_param = request.args.get("district")
        include_demo_raw = request.args.get("include_demo", "true").strip().lower()
        include_demo = include_demo_raw not in {"false", "0", "no"}
        try:
            data = _merged_geo_evidence(district_param, include_demo)
        except (EvidenceValidationError, MemoryServiceError) as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        data["ok"] = True
        return jsonify(data), 200

    @application.post("/api/geo/evidence")
    def geo_add_evidence() -> tuple[Response, int]:
        """Record a user-submitted incident location, uploaded evidence pin, or road hazard."""
        try:
            body = _parse_json_object()
            record = geo_store.add_evidence(body)
            _get_memory_store().create_record(
                {
                    "id": record["id"],
                    "district_id": record["district_id"],
                    "latitude": record["location"]["lat"],
                    "longitude": record["location"]["lon"],
                    "evidence_category": record["evidence_type"],
                    "title": record["title"],
                    "description": record["description"],
                    "location_label": record["location"]["label"],
                    "timestamp": record["timestamp"],
                    "source": record["source"],
                    "stored_filename": record.get("stored_filename"),
                },
                upload_dir=application.config["UPLOAD_FOLDER"],
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except (EvidenceValidationError, MemoryServiceError) as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "evidence": record}), 201

    @application.post("/api/geo/route")
    def geo_calculate_route() -> tuple[Response, int]:
        """Calculate an OSRM road route with mandatory disaster safety warnings."""
        try:
            body = _parse_json_object()
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

        district_id = body.get("district_id")
        district_filter: str | None = None
        if isinstance(district_id, str) and district_id.strip():
            try:
                district_filter = get_district(district_id)["id"]
            except EvidenceValidationError as exc:
                return jsonify({"ok": False, "error": exc.message}), exc.status_code

        try:
            merged = _merged_geo_evidence(
                district_filter,
                include_demo=True,
                category_filter="blocked_roads",
            )
            hazards = merged["items"]
        except (EvidenceValidationError, MemoryServiceError):
            hazards = geo_store.list_blocked_road_reports(district_id=district_filter)
        try:
            route = calculate_osrm_route(
                origin_lat=body.get("origin_lat"),
                origin_lon=body.get("origin_lon"),
                dest_lat=body.get("dest_lat"),
                dest_lon=body.get("dest_lon"),
                osrm_base_url=application.config["OSRM_BASE_URL"],
                timeout_seconds=application.config["OSRM_TIMEOUT_SECONDS"],
                blocked_road_reports=hazards,
            )
        except RoutingServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "route": route}), 200

    def _parse_int_arg(name: str, default: int | None, minimum: int, maximum: int) -> int | None:
        raw = request.args.get(name)
        if raw is None or raw.strip() == "":
            return default
        try:
            val = int(raw.strip())
        except ValueError as exc:
            raise ValueError(f"Query parameter '{name}' must be an integer.") from exc
        if val < minimum or val > maximum:
            raise ValueError(f"Query parameter '{name}' must be between {minimum} and {maximum}.")
        return val

    @application.get("/api/memory/records")
    def memory_list_records() -> tuple[Response, int]:
        """Retrieve filtered chronological Disaster Memory records and proximity groups."""
        district_param = request.args.get("district")
        category_param = request.args.get("category")
        sort_param = request.args.get("sort", "desc")
        proximity_param = request.args.get(
            "proximity_m",
            application.config["MEMORY_PROXIMITY_METERS"],
        )
        try:
            page = _parse_int_arg("page", 1, 1, 100_000) or 1
            per_page = _parse_int_arg("per_page", None, 1, 200)
            payload = _get_memory_store().list_records(
                district_id=district_param,
                category=category_param,
                sort_order=sort_param,
                proximity_meters=proximity_param,
                upload_dir=application.config["UPLOAD_FOLDER"],
                page=page,
                per_page=per_page,
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        payload["ok"] = True
        return jsonify(payload), 200

    @application.post("/api/memory/records")
    def memory_create_record() -> tuple[Response, int]:
        """Persist a new disaster observation into SQLite Disaster Memory."""
        try:
            body = _parse_json_object()
            record = _get_memory_store().create_record(
                body,
                upload_dir=application.config["UPLOAD_FOLDER"],
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "record": record}), 201

    @application.get("/api/memory/records/<record_id>")
    def memory_get_record(record_id: str) -> tuple[Response, int]:
        """Retrieve a single Disaster Memory observation and image availability."""
        try:
            record = _get_memory_store().get_record(
                record_id,
                upload_dir=application.config["UPLOAD_FOLDER"],
            )
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "record": record}), 200

    @application.post("/api/memory/compare")
    def memory_compare_images() -> tuple[Response, int]:
        """Compare two location-matched evidence images safely."""
        try:
            body = _parse_json_object()
            proximity_m = float(
                body.get("proximity_meters") or application.config["MEMORY_PROXIMITY_METERS"]
            )
            comparison = compare_memory_images(
                store=_get_memory_store(),
                record_id_a=str(body.get("record_id_a") or ""),
                record_id_b=str(body.get("record_id_b") or ""),
                upload_dir=application.config["UPLOAD_FOLDER"],
                proximity_meters=proximity_m,
                max_pixels=application.config["MAX_IMAGE_PIXELS"],
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        comparison["ok"] = True
        return jsonify(comparison), 200

    @application.post("/api/memory/records/<record_id>/verify")
    def memory_verify_record(record_id: str) -> tuple[Response, int]:
        """Update human verification status for an evidence record."""
        try:
            body = _parse_json_object()
            updated = _get_memory_store().update_verification_status(
                record_id=record_id,
                verification_status=str(body.get("verification_status") or ""),
                verifier_note=str(body.get("verifier_note") or ""),
                upload_dir=application.config["UPLOAD_FOLDER"],
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        return jsonify({"ok": True, "record": updated}), 200

    @application.post("/api/agents/assess")
    def agents_assess_record() -> tuple[Response, int]:
        """Execute the 5-agent explainable rule-based assessment pipeline."""
        try:
            body = _parse_json_object()
            proximity_raw = body.get("proximity_meters")
            proximity_m = (
                float(proximity_raw)
                if proximity_raw is not None and proximity_raw != ""
                else float(application.config["MEMORY_PROXIMITY_METERS"])
            )
            custom_weights = body.get("weights") or application.config["AGENT_PRIORITY_WEIGHTS"]
            assessment = run_multi_agent_assessment(
                record_id=str(body.get("record_id") or ""),
                memory_store=_get_memory_store(),
                geo_store=geo_store,
                upload_dir=application.config["UPLOAD_FOLDER"],
                proximity_meters=proximity_m,
                max_pixels=application.config["MAX_IMAGE_PIXELS"],
                weights=custom_weights,
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except (OrchestrationError, MemoryServiceError) as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        assessment["ok"] = True
        return jsonify(assessment), 200

    @application.get("/api/agents/history")
    def agents_history() -> tuple[Response, int]:
        """Retrieve paginated multi-agent processing runs."""
        record_id = request.args.get("record_id")
        try:
            page = _parse_int_arg("page", 1, 1, 100_000) or 1
            per_page = _parse_int_arg("per_page", 25, 1, 100) or 25
            offset = (page - 1) * per_page
            store = _get_memory_store()
            runs = store.list_agent_runs(record_id=record_id, limit=per_page, offset=offset)
            total_runs = store.count_agent_runs(record_id=record_id)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code
        total_pages = max(1, (total_runs + per_page - 1) // per_page) if total_runs > 0 else 1
        return (
            jsonify(
                {
                    "ok": True,
                    "runs": runs,
                    "pagination": {
                        "page": page,
                        "per_page": per_page,
                        "total_records": total_runs,
                        "total_pages": total_pages,
                        "has_next": page < total_pages,
                        "has_prev": page > 1,
                    },
                }
            ),
            200,
        )

    @application.get("/api/agents/runs/<run_id>")
    def agents_get_run(run_id: str) -> tuple[Response, int]:
        """Retrieve a specific persisted multi-agent assessment run."""
        try:
            assessment = _get_memory_store().get_agent_run(run_id)
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code
        assessment["ok"] = True
        return jsonify(assessment), 200

    @application.get("/api/agents/runs/<run_id>/export")
    def agents_export_run(run_id: str) -> Response | tuple[Response, int]:
        """Export an incident assessment report in JSON or Markdown format."""
        fmt = request.args.get("format", "json").strip().lower()
        try:
            assessment = _get_memory_store().get_agent_run(run_id)
        except MemoryServiceError as exc:
            return jsonify({"ok": False, "error": exc.message}), exc.status_code

        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", str(assessment.get("run_id") or "assessment"))
        if fmt == "markdown" or fmt == "md":
            md_text = format_assessment_markdown(assessment)
            return Response(
                md_text,
                status=200,
                mimetype="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="resq_trace_{safe_id}.md"',
                    "Cache-Control": "no-store",
                },
            )

        import json as _json

        return Response(
            _json.dumps(assessment, indent=2),
            status=200,
            mimetype="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="resq_trace_{safe_id}.json"',
                "Cache-Control": "no-store",
            },
        )

    @application.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err: RequestEntityTooLarge) -> tuple[Response, int]:
        max_mb = application.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return (
            jsonify(
                {
                    "ok": False,
                    "error": f"Image exceeds the {max_mb} MB maximum upload limit.",
                }
            ),
            413,
        )

    @application.errorhandler(404)
    def handle_not_found(err: HTTPException) -> tuple[Response | str, int]:
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Endpoint not found."}), 404
        return (
            render_template(
                "index.html",
                app_name=application.config["APP_NAME"],
                app_version=application.config["APP_VERSION"],
                modules=SIDEBAR_MODULES,
                max_upload_mb=application.config["MAX_CONTENT_LENGTH"] // (1024 * 1024),
            ),
            404,
        )

    @application.errorhandler(Exception)
    def handle_unexpected_error(_err: Exception) -> tuple[Response, int]:
        application.logger.exception("Unhandled application error")
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "An internal error occurred while processing the request.",
                }
            ),
            500,
        )

    return application


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
