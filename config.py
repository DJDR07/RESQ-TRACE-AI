"""Application configuration for RESQ-TRACE AI."""

from __future__ import annotations

import os
import secrets
import tempfile
from pathlib import Path


def _default_upload_dir() -> str:
    """Return an isolated temporary directory path for validated uploads."""
    configured = os.environ.get("UPLOAD_FOLDER")
    if configured:
        return configured
    return str(Path(tempfile.gettempdir()) / "resq_trace_ai_uploads")


def _default_memory_db_path() -> str:
    """Return configurable SQLite path for Disaster Memory storage."""
    configured = os.environ.get("DISASTER_MEMORY_DB_PATH")
    if configured:
        return configured
    return str(Path(tempfile.gettempdir()) / "resq_trace_ai_memory.db")


class Config:
    """Base configuration with secure defaults."""

    APP_NAME: str = "RESQ-TRACE AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = os.environ.get("FLASK_ENV", "production")

    # Ephemeral fallback ensures no hardcoded static secret is ever committed.
    SECRET_KEY: str = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    # Strict 5 MB upload ceiling enforced by Flask/Werkzeug and service layer.
    MAX_CONTENT_LENGTH: int = 5 * 1024 * 1024
    ALLOWED_IMAGE_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG"})
    FORMAT_TO_EXTENSION: dict[str, str] = {
        "JPEG": ".jpg",
        "PNG": ".png",
    }

    UPLOAD_FOLDER: str = _default_upload_dir()
    MAX_IMAGE_PIXELS: int = 25_000_000  # Guard against decompression bombs
    TEMP_FILE_TTL_SECONDS: int = 3600

    # Configurable Open-Source Routing Machine (OSRM) endpoint
    OSRM_BASE_URL: str = os.environ.get("OSRM_BASE_URL", "https://router.project-osrm.org").rstrip("/")
    OSRM_TIMEOUT_SECONDS: float = float(os.environ.get("OSRM_TIMEOUT_SECONDS", "6.0"))

    # Configurable Disaster Memory SQLite database & proximity grouping
    DISASTER_MEMORY_DB_PATH: str = _default_memory_db_path()
    MEMORY_PROXIMITY_METERS: float = float(os.environ.get("MEMORY_PROXIMITY_METERS", "500.0"))

    # Configurable evidence-based priority scoring weights (normalized to 100)
    AGENT_PRIORITY_WEIGHTS: dict[str, float] = {
        "evidence_completeness": 20.0,
        "verification_status": 20.0,
        "report_recency": 20.0,
        "nearby_observations": 20.0,
        "reported_infrastructure_impact": 20.0,
    }


class DevelopmentConfig(Config):
    """Local development configuration."""

    ENVIRONMENT: str = "development"
    DEBUG: bool = False


class TestingConfig(Config):
    """Automated test configuration."""

    ENVIRONMENT: str = "testing"
    TESTING: bool = True


CONFIG_MAP: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": Config,
}
