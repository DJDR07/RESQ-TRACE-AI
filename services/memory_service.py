"""Persistent SQLite Disaster Memory, proximity clustering, and image comparison service."""

from __future__ import annotations

import json
import math
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageChops, ImageOps, ImageStat, UnidentifiedImageError

from services.analysis_service import analyze_pil_image
from services.image_service import (
    SAFE_STORED_FILENAME_RE,
    ensure_upload_dir,
    resolve_safe_upload_path,
)
from services.location_service import (
    LocationValidationError,
    normalize_timestamp,
    validate_coordinates,
)
from services.map_service import ALLOWED_EVIDENCE_TYPES, ODISHA_DISTRICTS

EPHEMERAL_STORAGE_NOTICE = (
    "Deployment Notice: SQLite data stored on Render's ephemeral local filesystem may be lost "
    "after restarts or redeployments. Configure DISASTER_MEMORY_DB_PATH to persistent disk or "
    "migrate to managed PostgreSQL for durable production retention."
)

COMPARISON_SAFETY_NOTICE = (
    "PRELIMINARY AUTOMATED SIGNAL COMPARISON ONLY — Human verification by trained emergency "
    "responders is required. Changes in brightness, contrast, or pixel similarity do NOT prove "
    "that floodwater has increased, buildings have collapsed, or disaster severity has changed."
)

_EARTH_RADIUS_METERS = 6_371_000.0
_COMPARE_GRID_SIZE = (128, 128)


class MemoryServiceError(Exception):
    """Raised when Disaster Memory validation, lookup, or DB operations fail."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS-84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lam / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(_EARTH_RADIUS_METERS * c, 1)


def _validate_proximity_meters(value: Any, default: float = 500.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise MemoryServiceError("Proximity threshold must be a positive number in meters.")
    try:
        meters = float(value)
    except (TypeError, ValueError) as exc:
        raise MemoryServiceError("Proximity threshold must be a valid number in meters.") from exc
    if not math.isfinite(meters) or meters <= 0 or meters > 50_000:
        raise MemoryServiceError("Proximity threshold must be between 1 and 50,000 meters.")
    return round(meters, 1)


class DisasterMemoryStore:
    """Parameterized SQLite persistence and proximity-memory manager."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=5.0)
            conn.row_factory = sqlite3.Row
            return conn
        except OSError as exc:
            raise MemoryServiceError(
                "Unable to access Disaster Memory storage.",
                status_code=500,
            ) from exc

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager that always commits/rolls back AND closes the SQLite connection."""
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        try:
            with self._connection() as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS evidence_records (
                        id TEXT PRIMARY KEY,
                        district_id TEXT NOT NULL,
                        latitude REAL NOT NULL,
                        longitude REAL NOT NULL,
                        evidence_category TEXT NOT NULL,
                        title TEXT NOT NULL,
                        description TEXT NOT NULL,
                        location_label TEXT NOT NULL,
                        timestamp TEXT NOT NULL,
                        source TEXT NOT NULL,
                        verification_status TEXT NOT NULL,
                        stored_filename TEXT,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_evidence_district ON evidence_records (district_id)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_evidence_timestamp ON evidence_records (timestamp)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_evidence_district_cat_ts "
                    "ON evidence_records (district_id, evidence_category, timestamp DESC)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_evidence_coords "
                    "ON evidence_records (district_id, latitude, longitude)"
                )
                existing_cols = {
                    row["name"]
                    for row in conn.execute("PRAGMA table_info(evidence_records)").fetchall()
                }
                if "verifier_note" not in existing_cols:
                    conn.execute("ALTER TABLE evidence_records ADD COLUMN verifier_note TEXT")
                if "verified_at" not in existing_cols:
                    conn.execute("ALTER TABLE evidence_records ADD COLUMN verified_at TEXT")

                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS agent_runs (
                        run_id TEXT PRIMARY KEY,
                        record_id TEXT NOT NULL,
                        priority_score REAL NOT NULL,
                        priority_category TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_agent_runs_created ON agent_runs (created_at)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_agent_runs_record_created "
                    "ON agent_runs (record_id, created_at DESC)"
                )
        except sqlite3.Error as exc:
            raise MemoryServiceError(
                "Failed to initialize Disaster Memory database.",
                status_code=500,
            ) from exc

    def check_health(self) -> bool:
        """Verify SQLite database connectivity and schema availability."""
        try:
            with self._connection() as conn:
                conn.execute("SELECT 1 FROM evidence_records LIMIT 1").fetchone()
            return True
        except (sqlite3.Error, MemoryServiceError):
            return False

    def _row_to_dict(
        self,
        row: sqlite3.Row,
        upload_base_dir: Path | None = None,
    ) -> dict[str, Any]:
        stored_filename = row["stored_filename"]
        image_available = False
        preview_url = None
        if stored_filename and upload_base_dir is not None and SAFE_STORED_FILENAME_RE.fullmatch(stored_filename):
            candidate = (upload_base_dir / stored_filename).resolve()
            if candidate.is_relative_to(upload_base_dir) and candidate.is_file():
                image_available = True
                preview_url = f"/api/uploads/{stored_filename}"

        keys = row.keys()
        return {
            "id": row["id"],
            "district_id": row["district_id"],
            "district_name": ODISHA_DISTRICTS.get(row["district_id"], {}).get(
                "name", row["district_id"]
            ),
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "evidence_category": row["evidence_category"],
            "title": row["title"],
            "description": row["description"],
            "location_label": row["location_label"],
            "timestamp": row["timestamp"],
            "source": row["source"],
            "verification_status": row["verification_status"],
            "stored_filename": stored_filename,
            "image_available": image_available,
            "preview_url": preview_url,
            "verifier_note": row["verifier_note"] if "verifier_note" in keys else None,
            "verified_at": row["verified_at"] if "verified_at" in keys else None,
            "created_at": row["created_at"],
        }

    def create_record(
        self,
        payload: dict[str, Any],
        upload_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        """Validate and persist an evidence observation using parameterized SQL."""
        if not isinstance(payload, dict):
            raise MemoryServiceError("Evidence record payload must be a JSON object.")

        district_id = str(payload.get("district_id", "")).strip().lower()
        if district_id not in ODISHA_DISTRICTS:
            raise MemoryServiceError("Valid Odisha district_id is required.")

        category = str(
            payload.get("evidence_category") or payload.get("evidence_type") or ""
        ).strip()
        if category not in ALLOWED_EVIDENCE_TYPES:
            raise MemoryServiceError("Invalid evidence_category.")

        try:
            lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
            timestamp = normalize_timestamp(payload.get("timestamp"))
        except LocationValidationError as exc:
            raise MemoryServiceError(exc.message, status_code=exc.status_code) from exc

        title = str(payload.get("title", "")).strip()
        if not title or len(title) > 120:
            raise MemoryServiceError("Title is required and must be 120 characters or fewer.")

        source = str(payload.get("source", "")).strip()
        if not source or len(source) > 120:
            raise MemoryServiceError("Source is required and must be 120 characters or fewer.")

        description = str(payload.get("description", "")).strip()
        if len(description) > 500:
            raise MemoryServiceError("Description must be 500 characters or fewer.")
        if not description:
            description = "Field observation recorded without extended notes."

        location_label = str(payload.get("location_label", "")).strip()
        if len(location_label) > 100:
            raise MemoryServiceError("Location label must be 100 characters or fewer.")
        if not location_label:
            location_label = f"{ODISHA_DISTRICTS[district_id]['name']} ({lat}, {lon})"

        staged_image = payload.get("stored_filename")
        if staged_image is not None and staged_image != "":
            if not isinstance(staged_image, str) or not SAFE_STORED_FILENAME_RE.fullmatch(
                staged_image.strip()
            ):
                raise MemoryServiceError("Invalid staged image identifier.")
            staged_image = staged_image.strip()
        else:
            staged_image = None

        record_id = str(payload.get("id") or f"MEM-{secrets.token_hex(4).upper()}")
        if len(record_id) > 32:
            raise MemoryServiceError("Invalid evidence record identifier.")

        created_at = datetime.now(timezone.utc).isoformat()
        verification_status = "unverified"

        try:
            with self._connection() as conn:
                conn.execute(
                    """
                    INSERT INTO evidence_records (
                        id, district_id, latitude, longitude, evidence_category,
                        title, description, location_label, timestamp, source,
                        verification_status, stored_filename, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record_id,
                        district_id,
                        lat,
                        lon,
                        category,
                        title,
                        description,
                        location_label,
                        timestamp,
                        source,
                        verification_status,
                        staged_image,
                        created_at,
                    ),
                )
        except sqlite3.Error as exc:
            raise MemoryServiceError(
                "Failed to persist evidence record to database.",
                status_code=500,
            ) from exc

        image_available = False
        preview_url = None
        if staged_image and upload_dir is not None:
            base_dir = ensure_upload_dir(upload_dir)
            candidate = (base_dir / staged_image).resolve()
            if candidate.is_relative_to(base_dir) and candidate.is_file():
                image_available = True
                preview_url = f"/api/uploads/{staged_image}"

        return {
            "id": record_id,
            "district_id": district_id,
            "district_name": ODISHA_DISTRICTS[district_id]["name"],
            "latitude": lat,
            "longitude": lon,
            "evidence_category": category,
            "title": title,
            "description": description,
            "location_label": location_label,
            "timestamp": timestamp,
            "source": source,
            "verification_status": verification_status,
            "stored_filename": staged_image,
            "image_available": image_available,
            "preview_url": preview_url,
            "verifier_note": None,
            "verified_at": None,
            "created_at": created_at,
        }

    def get_record(
        self,
        record_id: str,
        upload_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        """Fetch a single evidence record by ID."""
        if not isinstance(record_id, str) or not record_id.strip() or len(record_id.strip()) > 32:
            raise MemoryServiceError("Invalid evidence record ID.", status_code=400)
        clean_id = record_id.strip()
        try:
            with self._connection() as conn:
                row = conn.execute(
                    "SELECT * FROM evidence_records WHERE id = ?",
                    (clean_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Database query error.", status_code=500) from exc

        if row is None:
            raise MemoryServiceError("Evidence record not found.", status_code=404)
        base_dir = ensure_upload_dir(upload_dir) if upload_dir is not None else None
        return self._row_to_dict(row, upload_base_dir=base_dir)

    def list_records(
        self,
        district_id: str | None = None,
        category: str | None = None,
        sort_order: str = "desc",
        proximity_meters: Any = 500.0,
        upload_dir: str | Path | None = None,
        page: int = 1,
        per_page: int | None = None,
    ) -> dict[str, Any]:
        """Query timeline records (with optional pagination), proximity clusters, and SQL stats."""
        clauses: list[str] = []
        params: list[Any] = []

        if district_id is not None and district_id.strip() != "":
            d_key = district_id.strip().lower()
            if d_key not in ODISHA_DISTRICTS:
                raise MemoryServiceError("Unknown Odisha district filter.", status_code=404)
            clauses.append("district_id = ?")
            params.append(d_key)

        if category is not None and category.strip() != "":
            cat_key = category.strip()
            if cat_key not in ALLOWED_EVIDENCE_TYPES:
                raise MemoryServiceError("Invalid evidence category filter.", status_code=400)
            clauses.append("evidence_category = ?")
            params.append(cat_key)

        if page < 1:
            raise MemoryServiceError("Page number must be >= 1.", status_code=400)
        if per_page is not None and (per_page < 1 or per_page > 200):
            raise MemoryServiceError("per_page must be between 1 and 200.", status_code=400)

        order_sql = "ASC" if str(sort_order).strip().lower() == "asc" else "DESC"
        prox_m = _validate_proximity_meters(proximity_meters)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        base_dir = ensure_upload_dir(upload_dir) if upload_dir is not None else None

        try:
            with self._connection() as conn:
                agg = conn.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total_count,
                        COALESCE(SUM(CASE WHEN verification_status = 'verified' THEN 1 ELSE 0 END), 0) AS verified_count
                    FROM evidence_records {where_sql}
                    """,
                    params,
                ).fetchone()
                total_records = int(agg["total_count"])
                verified_count = int(agg["verified_count"])
                unverified_count = total_records - verified_count

                daily_rows = conn.execute(
                    f"""
                    SELECT substr(timestamp, 1, 10) AS obs_day, COUNT(*) AS cnt
                    FROM evidence_records {where_sql}
                    GROUP BY obs_day
                    ORDER BY obs_day ASC
                    """,
                    params,
                ).fetchall()

                if per_page is not None:
                    offset = (page - 1) * per_page
                    rows = conn.execute(
                        f"SELECT * FROM evidence_records {where_sql} "
                        f"ORDER BY timestamp {order_sql}, created_at {order_sql} LIMIT ? OFFSET ?",
                        [*params, per_page, offset],
                    ).fetchall()
                else:
                    rows = conn.execute(
                        f"SELECT * FROM evidence_records {where_sql} "
                        f"ORDER BY timestamp {order_sql}, created_at {order_sql}",
                        params,
                    ).fetchall()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Database query error.", status_code=500) from exc

        records = [self._row_to_dict(row, upload_base_dir=base_dir) for row in rows]
        groups = group_records_by_proximity(records, proximity_meters=prox_m)
        timeline_series = [{"date": r["obs_day"], "count": int(r["cnt"])} for r in daily_rows]

        effective_per_page = per_page if per_page is not None else max(1, total_records)
        total_pages = max(1, math.ceil(total_records / effective_per_page)) if total_records > 0 else 1

        return {
            "records": records,
            "location_groups": groups,
            "proximity_threshold_meters": prox_m,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total_records": total_records,
                "total_pages": total_pages,
                "has_next": per_page is not None and page < total_pages,
                "has_prev": per_page is not None and page > 1,
            },
            "stats": {
                "total_records": total_records,
                "verified_count": verified_count,
                "unverified_count": unverified_count,
                "location_clusters_count": len(groups),
                "observations_over_time": timeline_series,
            },
            "deployment_notice": EPHEMERAL_STORAGE_NOTICE,
        }

    def list_records_for_geo(
        self,
        district_id: str | None = None,
        category: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """Lightweight SQL query for map display and hazard lookups without clustering or disk stat."""
        clauses: list[str] = []
        params: list[Any] = []
        if district_id is not None and district_id.strip() != "":
            d_key = district_id.strip().lower()
            if d_key not in ODISHA_DISTRICTS:
                raise MemoryServiceError("Unknown Odisha district filter.", status_code=404)
            clauses.append("district_id = ?")
            params.append(d_key)
        if category is not None and category.strip() != "":
            clauses.append("evidence_category = ?")
            params.append(category.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        bounded = max(1, min(int(limit), 1000))
        try:
            with self._connection() as conn:
                rows = conn.execute(
                    f"""
                    SELECT id, district_id, latitude, longitude, evidence_category,
                           title, description, location_label, timestamp, source,
                           verification_status, stored_filename
                    FROM evidence_records {where_sql}
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    [*params, bounded],
                ).fetchall()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Database query error.", status_code=500) from exc

        return [
            {
                "id": r["id"],
                "district_id": r["district_id"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "evidence_category": r["evidence_category"],
                "title": r["title"],
                "description": r["description"],
                "location_label": r["location_label"],
                "timestamp": r["timestamp"],
                "source": r["source"],
                "verification_status": r["verification_status"],
                "stored_filename": r["stored_filename"],
            }
            for r in rows
        ]

    def list_nearby_records(
        self,
        district_id: str,
        latitude: float,
        longitude: float,
        proximity_meters: float = 500.0,
        exclude_id: str | None = None,
        upload_dir: str | Path | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve observations within proximity_meters using an indexed lat/lon bounding box."""
        prox_m = _validate_proximity_meters(proximity_meters)
        d_lat = prox_m / 111_000.0
        cos_lat = max(0.2, math.cos(math.radians(latitude)))
        d_lon = prox_m / (111_000.0 * cos_lat)

        try:
            with self._connection() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM evidence_records
                    WHERE district_id = ?
                      AND latitude BETWEEN ? AND ?
                      AND longitude BETWEEN ? AND ?
                    ORDER BY timestamp ASC
                    """,
                    (
                        district_id.strip().lower(),
                        latitude - d_lat,
                        latitude + d_lat,
                        longitude - d_lon,
                        longitude + d_lon,
                    ),
                ).fetchall()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Database query error.", status_code=500) from exc

        base_dir = ensure_upload_dir(upload_dir) if upload_dir is not None else None
        nearby: list[dict[str, Any]] = []
        for row in rows:
            if exclude_id and row["id"] == exclude_id:
                continue
            dist = haversine_distance_meters(latitude, longitude, float(row["latitude"]), float(row["longitude"]))
            if dist <= prox_m:
                item = self._row_to_dict(row, upload_base_dir=base_dir)
                item["distance_meters"] = dist
                nearby.append(item)
        return nearby

    def update_verification_status(
        self,
        record_id: str,
        verification_status: str,
        verifier_note: str = "",
        upload_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        """Update human verification status on an evidence record in a single transaction."""
        allowed_statuses = {"verified", "unverified", "flagged"}
        clean_status = str(verification_status or "").strip().lower()
        if clean_status not in allowed_statuses:
            raise MemoryServiceError(
                "Invalid verification_status. Allowed values: verified, unverified, flagged.",
                status_code=400,
            )

        clean_note = str(verifier_note or "").strip()
        if len(clean_note) > 300:
            raise MemoryServiceError("Verifier note must be 300 characters or fewer.", status_code=400)

        if not isinstance(record_id, str) or not record_id.strip() or len(record_id.strip()) > 32:
            raise MemoryServiceError("Invalid evidence record ID.", status_code=400)
        clean_id = record_id.strip()
        verified_at = datetime.now(timezone.utc).isoformat() if clean_status == "verified" else None

        try:
            with self._connection() as conn:
                cur = conn.execute(
                    """
                    UPDATE evidence_records
                    SET verification_status = ?, verifier_note = ?, verified_at = ?
                    WHERE id = ?
                    """,
                    (clean_status, clean_note or None, verified_at, clean_id),
                )
                if cur.rowcount == 0:
                    raise MemoryServiceError("Evidence record not found.", status_code=404)
                row = conn.execute(
                    "SELECT * FROM evidence_records WHERE id = ?",
                    (clean_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Failed to update verification status.", status_code=500) from exc

        base_dir = ensure_upload_dir(upload_dir) if upload_dir is not None else None
        return self._row_to_dict(row, upload_base_dir=base_dir)

    def save_agent_run(self, assessment: dict[str, Any]) -> None:
        """Persist an explainable multi-agent assessment run for traceability."""
        try:
            with self._connection() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_runs (
                        run_id, record_id, priority_score, priority_category, payload_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        assessment["run_id"],
                        assessment["record_id"],
                        float(assessment["priority_assessment"]["priority_score"]),
                        str(assessment["priority_assessment"]["priority_category"]),
                        json.dumps(assessment),
                        assessment["executed_at_utc"],
                    ),
                )
        except sqlite3.Error as exc:
            raise MemoryServiceError("Failed to persist agent processing history.", status_code=500) from exc

    def list_agent_runs(
        self,
        record_id: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Retrieve paginated multi-agent processing history summaries."""
        bounded_limit = max(1, min(int(limit), 100))
        bounded_offset = max(0, int(offset))
        try:
            with self._connection() as conn:
                if record_id and record_id.strip():
                    rows = conn.execute(
                        """
                        SELECT run_id, record_id, priority_score, priority_category, created_at
                        FROM agent_runs
                        WHERE record_id = ?
                        ORDER BY created_at DESC
                        LIMIT ? OFFSET ?
                        """,
                        (record_id.strip(), bounded_limit, bounded_offset),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT run_id, record_id, priority_score, priority_category, created_at
                        FROM agent_runs
                        ORDER BY created_at DESC
                        LIMIT ? OFFSET ?
                        """,
                        (bounded_limit, bounded_offset),
                    ).fetchall()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Failed to load agent processing history.", status_code=500) from exc

        return [
            {
                "run_id": r["run_id"],
                "record_id": r["record_id"],
                "priority_score": r["priority_score"],
                "priority_category": r["priority_category"],
                "executed_at_utc": r["created_at"],
            }
            for r in rows
        ]

    def count_agent_runs(self, record_id: str | None = None) -> int:
        """Count total persisted multi-agent runs for pagination."""
        try:
            with self._connection() as conn:
                if record_id and record_id.strip():
                    row = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM agent_runs WHERE record_id = ?",
                        (record_id.strip(),),
                    ).fetchone()
                else:
                    row = conn.execute("SELECT COUNT(*) AS cnt FROM agent_runs").fetchone()
            return int(row["cnt"])
        except sqlite3.Error as exc:
            raise MemoryServiceError("Failed to count agent processing history.", status_code=500) from exc

    def get_agent_run(self, run_id: str) -> dict[str, Any]:
        """Retrieve a full persisted multi-agent assessment run by run_id."""
        if not isinstance(run_id, str) or not run_id.strip() or len(run_id.strip()) > 40:
            raise MemoryServiceError("Invalid run_id.", status_code=400)
        try:
            with self._connection() as conn:
                row = conn.execute(
                    "SELECT payload_json FROM agent_runs WHERE run_id = ?",
                    (run_id.strip(),),
                ).fetchone()
        except sqlite3.Error as exc:
            raise MemoryServiceError("Failed to retrieve agent run.", status_code=500) from exc

        if row is None:
            raise MemoryServiceError("Assessment run not found.", status_code=404)
        return json.loads(row["payload_json"])


def group_records_by_proximity(
    records: list[dict[str, Any]],
    proximity_meters: float = 500.0,
) -> list[dict[str, Any]]:
    """Group records strictly by geographic distance, never by district name alone."""
    clusters: list[dict[str, Any]] = []

    for rec in records:
        lat = float(rec["latitude"])
        lon = float(rec["longitude"])
        matched_cluster = None
        matched_dist = 0.0

        for cluster in clusters:
            dist = haversine_distance_meters(
                cluster["anchor_lat"],
                cluster["anchor_lon"],
                lat,
                lon,
            )
            if dist <= proximity_meters:
                matched_cluster = cluster
                matched_dist = dist
                break

        if matched_cluster is None:
            cluster_id = f"LOC-{len(clusters) + 1:02d}"
            item_copy = dict(rec)
            item_copy["distance_from_anchor_meters"] = 0.0
            clusters.append(
                {
                    "cluster_id": cluster_id,
                    "anchor_lat": lat,
                    "anchor_lon": lon,
                    "district_id": rec["district_id"],
                    "district_name": rec["district_name"],
                    "location_label": rec["location_label"],
                    "proximity_threshold_meters": proximity_meters,
                    "max_distance_meters": 0.0,
                    "records": [item_copy],
                }
            )
        else:
            item_copy = dict(rec)
            item_copy["distance_from_anchor_meters"] = matched_dist
            matched_cluster["records"].append(item_copy)
            if matched_dist > matched_cluster["max_distance_meters"]:
                matched_cluster["max_distance_meters"] = matched_dist

    for cluster in clusters:
        cluster["records"].sort(key=lambda item: item["timestamp"])
        cluster["records_count"] = len(cluster["records"])
        cluster["comparable_images_count"] = sum(
            1 for item in cluster["records"] if item.get("image_available")
        )

    return clusters


def _open_verified_image(upload_dir: str | Path, stored_filename: str, max_pixels: int) -> tuple[Image.Image, str, int]:
    try:
        path = resolve_safe_upload_path(upload_dir, stored_filename)
    except ValueError as exc:
        raise MemoryServiceError("Invalid image identifier.", status_code=400) from exc
    except FileNotFoundError as exc:
        raise MemoryServiceError(
            "Linked evidence image is missing from temporary storage.",
            status_code=404,
        ) from exc

    previous_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        raw_bytes = path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as probe:
            fmt = (probe.format or "").upper()
            probe.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            img.load()
            orientation = img.getexif().get(274, 1)
            oriented = ImageOps.exif_transpose(img) if orientation != 1 else img.copy()
            return oriented, fmt, len(raw_bytes)
    except Image.DecompressionBombError as exc:
        raise MemoryServiceError("Image exceeds safe processing dimensions.", status_code=400) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise MemoryServiceError("Corrupted or unreadable evidence image.", status_code=400) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max


def _to_compare_gray(img: Image.Image) -> Image.Image:
    """Downscale before grayscale conversion to avoid full-resolution intermediate allocations."""
    work = img.copy()
    work.thumbnail((256, 256), Image.Resampling.BILINEAR)
    return work.convert("L").resize(_COMPARE_GRID_SIZE, Image.Resampling.BILINEAR)


def _compute_histogram_cosine_similarity(gray_a: Image.Image, gray_b: Image.Image) -> float:
    hist_a = gray_a.histogram()
    hist_b = gray_b.histogram()
    dot = sum(a * b for a, b in zip(hist_a, hist_b))
    norm_a = math.sqrt(sum(a * a for a in hist_a))
    norm_b = math.sqrt(sum(b * b for b in hist_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round((dot / (norm_a * norm_b)) * 100.0, 1)


def compare_memory_images(
    store: DisasterMemoryStore,
    record_id_a: str,
    record_id_b: str,
    upload_dir: str | Path,
    proximity_meters: float = 500.0,
    max_pixels: int = 25_000_000,
    record_a_override: dict[str, Any] | None = None,
    record_b_override: dict[str, Any] | None = None,
    precomputed_metrics_b: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two location-matched evidence images without fabricating semantic claims."""
    if not record_id_a or not record_id_b or record_id_a.strip() == record_id_b.strip():
        raise MemoryServiceError("Select two distinct evidence records to compare.")

    rec_a = record_a_override or store.get_record(record_id_a, upload_dir=upload_dir)
    rec_b = record_b_override or store.get_record(record_id_b, upload_dir=upload_dir)

    distance_m = haversine_distance_meters(
        rec_a["latitude"],
        rec_a["longitude"],
        rec_b["latitude"],
        rec_b["longitude"],
    )
    if distance_m > proximity_meters:
        raise MemoryServiceError(
            f"Selected observations are {distance_m} m apart, exceeding the {proximity_meters} m "
            "location grouping threshold. Only observations from nearby locations can be compared.",
            status_code=400,
        )

    if not rec_a.get("stored_filename") or not rec_b.get("stored_filename"):
        raise MemoryServiceError(
            "Both evidence records must have an associated uploaded image for comparison.",
            status_code=400,
        )

    img_a, fmt_a, size_a = _open_verified_image(upload_dir, rec_a["stored_filename"], max_pixels)
    img_b, fmt_b, size_b = _open_verified_image(upload_dir, rec_b["stored_filename"], max_pixels)

    metrics_a = analyze_pil_image(img_a, image_format=fmt_a, size_bytes=size_a)
    if precomputed_metrics_b is not None:
        metrics_b = {"measurements": precomputed_metrics_b}
    else:
        metrics_b = analyze_pil_image(img_b, image_format=fmt_b, size_bytes=size_b)

    dim_a = metrics_a["measurements"]["dimensions"]
    dim_b = metrics_b["measurements"]["dimensions"]
    bright_a = metrics_a["measurements"]["brightness"]
    bright_b = metrics_b["measurements"]["brightness"]
    con_a = metrics_a["measurements"]["contrast"]
    con_b = metrics_b["measurements"]["contrast"]

    ar_a = float(dim_a["aspect_ratio"])
    ar_b = float(dim_b["aspect_ratio"])
    ar_diff_ratio = abs(ar_a - ar_b) / max(ar_a, ar_b, 1e-6)
    comparable = ar_diff_ratio <= 0.25

    similarity_result: dict[str, Any]
    if comparable:
        gray_a = _to_compare_gray(img_a)
        gray_b = _to_compare_gray(img_b)
        diff_img = ImageChops.difference(gray_a, gray_b)
        mean_abs_diff = float(ImageStat.Stat(diff_img).mean[0])
        mean_abs_diff_pct = round((mean_abs_diff / 255.0) * 100.0, 1)
        pixel_similarity_pct = round(100.0 - mean_abs_diff_pct, 1)
        hist_similarity_pct = _compute_histogram_cosine_similarity(gray_a, gray_b)

        similarity_result = {
            "comparable": True,
            "comparability_note": "Aspect ratios are sufficiently aligned for preliminary pixel comparison.",
            "pixel_similarity_percent": pixel_similarity_pct,
            "mean_absolute_difference_percent": mean_abs_diff_pct,
            "histogram_similarity_percent": hist_similarity_pct,
        }
    else:
        similarity_result = {
            "comparable": False,
            "comparability_note": (
                f"Aspect ratios differ substantially ({ar_a}:1 vs {ar_b}:1). Pixel-to-pixel "
                "similarity was withheld to avoid misleading comparisons."
            ),
            "pixel_similarity_percent": None,
            "mean_absolute_difference_percent": None,
            "histogram_similarity_percent": None,
        }

    return {
        "distance_between_records_meters": distance_m,
        "proximity_threshold_meters": proximity_meters,
        "record_a": {
            "id": rec_a["id"],
            "title": rec_a["title"],
            "timestamp": rec_a["timestamp"],
            "source": rec_a["source"],
            "verification_status": rec_a["verification_status"],
            "preview_url": rec_a["preview_url"],
            "dimensions": dim_a,
            "brightness": bright_a,
            "contrast": con_a,
        },
        "record_b": {
            "id": rec_b["id"],
            "title": rec_b["title"],
            "timestamp": rec_b["timestamp"],
            "source": rec_b["source"],
            "verification_status": rec_b["verification_status"],
            "preview_url": rec_b["preview_url"],
            "dimensions": dim_b,
            "brightness": bright_b,
            "contrast": con_b,
        },
        "deltas": {
            "brightness_percent_diff": round(bright_b["percent"] - bright_a["percent"], 1),
            "contrast_stddev_diff": round(
                con_b["stddev_luminance"] - con_a["stddev_luminance"], 1
            ),
        },
        "similarity": similarity_result,
        "preliminary_notice": COMPARISON_SAFETY_NOTICE,
        "human_verification_required": True,
    }
