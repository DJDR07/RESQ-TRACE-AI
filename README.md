# RESQ-TRACE AI

**Evidence-Driven Disaster Intelligence and Emergency Response Decision-Support System (Odisha Coastal Pilot)**

RESQ-TRACE AI is a lightweight, modular Python Flask web application built to support cyclone and flood preparedness, visual evidence verification, geospatial coordination, persistent observation memory, and explainable rule-based responder triage—without fabricating AI predictions or live telemetry.

---

## Table of Contents

1. [Problem Statement](#problem-statement)
2. [Why Odisha Was Selected](#why-odisha-was-selected)
3. [Project Objectives](#project-objectives)
4. [System Architecture](#system-architecture)
5. [Technology Stack](#technology-stack)
6. [Main Features](#main-features)
7. [Five-Agent Rule-Based Architecture](#five-agent-rule-based-architecture)
8. [Explainable Priority Scoring](#explainable-priority-scoring)
9. [NavIC Readiness and Limitations](#navic-readiness-and-limitations)
10. [Open-Source Mapping and Routing Technologies](#open-source-mapping-and-routing-technologies)
11. [Installation and Local Setup](#installation-and-local-setup)
12. [Running Automated Tests](#running-automated-tests)
13. [Deployment and Storage Reliability](#deployment-and-storage-reliability)
14. [Data Attribution and Licensing](#data-attribution-and-licensing)
15. [Known Limitations](#known-limitations)

---

## Problem Statement

During cyclones and severe flooding, emergency control rooms receive fragmented, unverified field reports, low-quality or untraceable photos, and incomplete road status updates. Treating unverified crowd/field reports as confirmed emergencies causes misallocated rescue teams, while sending responders onto shortest-path road routes without ground verification risks lives. Emergency teams need a transparent, auditable system that preserves evidence provenance, separates objective measurements from unverified claims, and keeps human verification central to every decision.

## Why Odisha Was Selected

Odisha's coastline along the Bay of Bengal experiences recurring tropical cyclones, storm surges, and river-delta flooding across low-lying alluvial districts. The pilot targets seven key districts with **Kendrapara** and **Jagatsinghpur** prioritized:

- **Priority Pilot Districts**: `Kendrapara`, `Jagatsinghpur`
- **Additional Pilot Districts**: `Balasore`, `Bhadrak`, `Puri`, `Ganjam`, `Khordha`

## Project Objectives

- Validate and stage disaster image evidence safely with strict format, size, and binary integrity checks.
- Extract objective pixel signal metrics (never fabricating object or structural-damage detections).
- Provide an Odisha-focused interactive geospatial workspace with NavIC-ready location ingestion and OSRM road-routing warnings.
- Persist chronological observations in SQLite with coordinate-based proximity memory and preliminary side-by-side image comparison.
- Orchestrate an explainable five-agent rule-based decision-support pipeline with transparent priority scoring, human verification controls, and exportable reports.

## System Architecture

```mermaid
flowchart TB
    UI["Accessible Dark Navy & Amber Dashboard (HTML/CSS/JS + Leaflet)"]

    subgraph Flask["Python Flask Application (app.py)"]
        API_UP["/api/upload & /api/analyze"]
        API_GEO["/api/geo/* (Districts, Location, Evidence, Route)"]
        API_MEM["/api/memory/* (Timeline, Verify, Compare)"]
        API_AG["/api/agents/* (Assess, History, Export)"]
        HEALTH["/health"]
    end

    subgraph Services["Modular Services"]
        IMG["image_service.py (Pillow Validation & Temp Storage)"]
        ANA["analysis_service.py (Pixel Signal Metrics)"]
        LOC["location_service.py (GNSS & NavIC-Ready Schema)"]
        MAP["map_service.py (Odisha Districts & Evidence Layers)"]
        RT["routing_service.py (Configurable OSRM Client)"]
        MEM["memory_service.py (SQLite & Proximity Clustering)"]
        ORCH["orchestration_service.py (Pipeline & Report Export)"]
    end

    subgraph Agents["Five Rule-Based Agents (agents/)"]
        A1["1. Evidence Intelligence Agent"]
        A2["2. Geographic Intelligence Agent"]
        A3["3. Image Analysis Agent"]
        A4["4. Disaster Memory Agent"]
        A5["5. Response Planning Agent"]
    end

    UI --> API_UP
    UI --> API_GEO
    UI --> API_MEM
    UI --> API_AG
    UI --> HEALTH

    API_UP --> IMG
    API_UP --> ANA
    API_GEO --> LOC
    API_GEO --> MAP
    API_GEO --> RT
    API_MEM --> MEM
    API_AG --> ORCH

    ORCH --> A1
    ORCH --> A2
    ORCH --> A3
    ORCH --> A4
    ORCH --> A5

    A1 --> MEM
    A2 --> MAP
    A2 --> MEM
    A3 --> ANA
    A4 --> MEM
```

## Technology Stack

- **Backend**: Python 3, Flask `3.1.3`, Werkzeug `3.1.9`, Gunicorn `23.0.0`
- **Image Processing**: Pillow `13.0.0` (lightweight binary validation, EXIF normalization, luminance/contrast/Laplacian sharpness/edge-density/median-cut color metrics)
- **Persistence**: Python standard library `sqlite3` (parameterized SQL queries)
- **Frontend**: Semantic HTML5, accessible custom CSS (dark navy `#060d1a` and amber `#f59e0b`), vanilla ES6 JavaScript, Leaflet `1.9.4`
- **Routing & Map Tiles**: OpenStreetMap tiles and configurable OSRM HTTP API
- **Testing**: `pytest 9.1.1`

## Main Features

1. **Mission Control**: Live `/health` monitoring, operational status indicators, and a guided 9-step end-to-end evaluation walkthrough.
2. **AI Vision Lab**: Secure JPG/PNG upload (5 MB ceiling, Pillow `verify()`/`load()`, random hex filenames in isolated temp storage), live preview, deletion, and pixel-level signal analysis with explicit non-AI limitation notices.
3. **Odisha Geospatial Intelligence**: Interactive Leaflet map centered on Odisha districts, 5 toggleable disaster evidence layers, facility filters, NavIC-ready location intake, field/road-hazard reporting, and OSRM route planning with mandatory safety warnings.
4. **Disaster Memory Engine**: Parameterized SQLite timeline, district/category/chronological filters, Haversine proximity clustering, daily observation counts, single-record inspector, and preliminary same-location image comparison.
5. **Agent Command Centre**: Sequential 5-agent rule-based assessment, transparent priority scoring breakdown, human verification controls (`verified` / `unverified` / `flagged`), persisted processing history, and downloadable JSON/Markdown assessment reports.

## Five-Agent Rule-Based Architecture

> **Important**: This module implements **explainable rule-based multi-agent decision support**, not autonomous AI or LLM agents.

| Agent | Module | Responsibility |
| :--- | :--- | :--- |
| **1. Evidence Intelligence** | `agents/evidence_agent.py` | Audits record completeness, source, timestamp age, verification status, missing data, and clock/bounds anomalies. |
| **2. Geographic Intelligence** | `agents/geo_agent.py` | Evaluates Odisha district context, nearby observations within proximity threshold, conflicting categories, and local vs. simulated facilities. |
| **3. Image Analysis** | `agents/image_agent.py` | Runs Pillow signal analysis on staged images (skipping safely if missing) and explicitly states no object-detection model is connected. |
| **4. Disaster Memory** | `agents/memory_agent.py` | Compares current observations against prior nearby records in SQLite and performs preliminary same-location image comparison. |
| **5. Response Planning** | `agents/planning_agent.py` | Combines upstream outputs into a weighted priority score, human-verification safeguards, and traceable responder recommendations. |

## Explainable Priority Scoring

Configured via `Config.AGENT_PRIORITY_WEIGHTS` (default `20%` each, normalized to `100`):

- **Evidence Completeness (`20%`)**: Coordinates, source, timestamp, detailed description, and available image.
- **Verification Status (`20%`)**: `verified` (`1.0×`), `unverified` (`0.2×`), `flagged` (`0.1×`).
- **Report Recency (`20%`)**: `≤ 6h` (`1.0×`), `≤ 24h` (`0.75×`), `≤ 72h` (`0.45×`), older (`0.2×`).
- **Nearby Observations (`20%`)**: `≥ 3` nearby (`1.0×`), `1–2` (`0.6×`), `0` (`0.2×`).
- **Reported Infrastructure Impact (`20%`)**: Category weight (`blocked_roads` / `infrastructure_damage`: `1.0`, `flood_observations` / `cyclone_damage`: `0.8`, `emergency_facilities`: `0.35`), discounted (`× 0.65`) when unverified.

**Unverified Safeguard**: Unverified observations are capped at `74.0 / 100` (`Provisional`) and always emit an immediate recommendation to perform human verification before dispatch.

## NavIC Readiness and Limitations

- **Browser Geolocation**: After explicit user consent, captures latitude, longitude, timestamp, and accuracy via `navigator.geolocation`. Because browsers do not expose satellite constellation IDs, readings are strictly labeled **`Device GNSS location — satellite source not identified`** and never claimed to be NavIC.
- **NavIC Receiver Interface**: `services/location_service.py` accepts `navic_receiver` payloads (`latitude`, `longitude`, `timestamp`, `accuracy_meters`, `receiver_id`, and genuine `satellite_metadata`). No physical NavIC hardware bridge is integrated yet, and no satellite data is fabricated.

## Open-Source Mapping and Routing Technologies

- **Leaflet & OpenStreetMap**: Interactive map display with visible `&copy; OpenStreetMap contributors` attribution and offline resilience when tiles/CDN are unavailable.
- **OSRM (`services/routing_service.py`)**: Queries configurable `OSRM_BASE_URL` (defaults to `https://router.project-osrm.org`; override for a self-hosted OSRM server). Shortest/fastest road routes are explicitly marked **not safety-verified**; responders must confirm road passability on the ground.

## Installation and Local Setup

```powershell
# 1. Create and activate virtual environment (recommended)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install lightweight dependencies
pip install -r requirements.txt

# 3. Start the Flask application
python app.py
```

Open `http://127.0.0.1:5000` in your browser or check `http://127.0.0.1:5000/health`.

## Running Automated Tests

```powershell
python -m pytest -v
```

Test suites cover:
- `tests/test_upload.py`: Upload validation, Pillow verification, 5 MB limits, random filenames, path-traversal blocking, `/health`, and security headers.
- `tests/test_analysis.py`: Pixel signal analysis metrics, blur/brightness separation, corrupted-image handling, and `/api/analyze`.
- `tests/test_geospatial.py`: Coordinate validation, Odisha districts, browser vs. NavIC location labeling, evidence validation, OSRM routing/error handling, GeoJSON loading, and missing-data fallbacks.
- `tests/test_memory.py`: Parameterized SQLite storage, timeline sorting/filtering, proximity clustering, image comparison, DB error handling, and restart persistence.
- `tests/test_agents.py`: Individual rule-based agents, orchestration, priority scoring, verification updates, conflicting/missing evidence, and JSON/Markdown exports.

## Deployment and Storage Reliability

Render deployment is configured via [`render.yaml`](render.yaml):
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`
- **Health Check Path**: `/health`

### Storage & Persistence Considerations

> **Warning — Render Ephemeral Filesystem**: On Render's default free/ephemeral filesystem, local SQLite databases (`DISASTER_MEMORY_DB_PATH`) and temporarily staged images (`UPLOAD_FOLDER`) may be lost whenever the container restarts or redeploys.

- **Local SQLite (`DISASTER_MEMORY_DB_PATH`)**: Defaults to a temporary OS path (`resq_trace_ai_memory.db`). Set `DISASTER_MEMORY_DB_PATH` via environment variable to point to a persistent Render Disk mount (e.g., `/var/data/resq_trace_ai_memory.db`).
- **Uploaded Images (`UPLOAD_FOLDER`)**: Staged in temporary storage with TTL cleanup (`TEMP_FILE_TTL_SECONDS`, default `3600s`). Missing/expired images are handled gracefully without breaking SQLite history; for long-term media archival, configure durable object storage (e.g., S3-compatible storage) and a persistent `UPLOAD_FOLDER`.
- **Managed PostgreSQL Migration**: The `DisasterMemoryStore` interface in `services/memory_service.py` isolates all SQL queries behind a dedicated repository class, allowing direct migration from SQLite to managed PostgreSQL when scaling beyond a single-instance pilot.

## Data Attribution and Licensing

- **Map Tiles & Routing Road Network**: `© OpenStreetMap contributors` (Open Database License, ODbL 1.0 — https://www.openstreetmap.org/copyright).
- **Odisha District Outlines**: Currently uses simplified fallback sector polygons visibly labeled **`APPROXIMATE DEMO BOUNDARIES`** because external GeoJSON/OSM bulk downloads timed out in the local environment. A single-shot geoBoundaries downloader (`scripts/fetch_odisha_gis.py`, ODbL 1.0) is included for environments with faster connectivity.
- **Sample Markers**: Demonstration incident and facility markers are labeled **`SIMULATED DEMONSTRATION DATA`**.

## Known Limitations

- **No AI Object/Damage Detection Model**: `ai_vision_model` status is `not_connected`; the system measures pixel signal properties only and does not detect buildings, roads, floodwater, or people.
- **No Live Telemetry or Official GIS Registry**: No live government disaster feed, official Survey of India boundaries, or verified state shelter registry is connected.
- **External Network Dependency for Tiles & Public OSRM**: Offline or sandboxed environments cannot fetch OpenStreetMap tiles or query `router.project-osrm.org` unless a local OSRM server is configured via `OSRM_BASE_URL`.
- **Browser Testing**: Automated Python unit/API tests cover backend logic and HTML/DOM consistency; manual verification in a desktop/mobile browser is required for live Leaflet tile rendering and interactive `navigator.geolocation` prompts.
