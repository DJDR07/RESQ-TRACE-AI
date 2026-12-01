"""Single-shot downloader for Odisha ADM2 district GeoJSON boundaries via geoBoundaries.

Uses a strict 20-second HTTP timeout and at most one retry. Never calls Nominatim
or Overpass repeatedly and never fabricates boundaries or facilities.
"""

from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

USER_AGENT = "RESQ-TRACE-AI/0.1 (Odisha Disaster Pilot)"
GEOBOUNDARIES_SIMPLIFIED_URL = (
    "https://www.geoboundaries.org/data/snapshots/"
    "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
    "gbOpen/IND/ADM2/geoBoundaries-IND-ADM2_simplified.geojson"
)
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "odisha_gis" / "odisha_districts.geojson"

TARGET_DISTRICTS: list[dict[str, Any]] = [
    {"id": "kendrapara", "name": "Kendrapara", "priority": True, "aliases": {"kendrapara"}},
    {"id": "jagatsinghpur", "name": "Jagatsinghpur", "priority": True, "aliases": {"jagatsinghpur", "jagatsinghapur"}},
    {"id": "balasore", "name": "Balasore", "priority": False, "aliases": {"balasore", "baleshwar"}},
    {"id": "bhadrak", "name": "Bhadrak", "priority": False, "aliases": {"bhadrak"}},
    {"id": "puri", "name": "Puri", "priority": False, "aliases": {"puri"}},
    {"id": "ganjam", "name": "Ganjam", "priority": False, "aliases": {"ganjam"}},
    {"id": "khordha", "name": "Khordha", "priority": False, "aliases": {"khordha", "khurda"}},
]


def _download_once_with_single_retry(url: str, timeout: float = 20.0) -> dict[str, Any]:
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            print(f"Attempt {attempt + 1} failed: {exc}", flush=True)
            if attempt == 1:
                raise
            time.sleep(1.0)
    raise RuntimeError("Download failed")


def _geometry_center(geometry: dict[str, Any]) -> list[float]:
    pts: list[tuple[float, float]] = []
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        for ring in coords:
            for pt in ring:
                pts.append((float(pt[0]), float(pt[1])))
    elif gtype == "MultiPolygon":
        for poly in coords:
            for ring in poly:
                for pt in ring:
                    pts.append((float(pt[0]), float(pt[1])))
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return [round((min(lats) + max(lats)) / 2.0, 6), round((min(lons) + max(lons)) / 2.0, 6)]


def main() -> None:
    raw = _download_once_with_single_retry(GEOBOUNDARIES_SIMPLIFIED_URL, timeout=20.0)
    matched: dict[str, dict[str, Any]] = {}
    for feat in raw.get("features", []):
        props = feat.get("properties") or {}
        name = str(props.get("shapeName", "")).strip().lower()
        for target in TARGET_DISTRICTS:
            if target["id"] not in matched and name in target["aliases"]:
                matched[target["id"]] = feat

    if len(matched) != len(TARGET_DISTRICTS):
        missing = [t["name"] for t in TARGET_DISTRICTS if t["id"] not in matched]
        raise RuntimeError(f"Missing districts in geoBoundaries payload: {missing}")

    retrieved_at = datetime.now(timezone.utc).isoformat()
    out_features = []
    for target in TARGET_DISTRICTS:
        feat = matched[target["id"]]
        geom = feat["geometry"]
        props = feat.get("properties") or {}
        out_features.append(
            {
                "type": "Feature",
                "properties": {
                    "district_id": target["id"],
                    "name": target["name"],
                    "source_shape_name": props.get("shapeName"),
                    "shape_id": props.get("shapeID"),
                    "priority": target["priority"],
                    "kind": "district_boundary",
                    "center": _geometry_center(geom),
                    "source": "geoBoundaries gbOpen IND ADM2 (simplified)",
                    "licence": "Open Data Commons Open Database License 1.0 (ODbL 1.0)",
                    "attribution": "geoBoundaries (wmgeolab/geoBoundaries) · ODbL 1.0",
                    "retrieved_at_utc": retrieved_at,
                },
                "geometry": geom,
            }
        )

    collection = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "geoBoundaries gbOpen IND ADM2 (simplified)",
            "attribution": "geoBoundaries (wmgeolab/geoBoundaries) · ODbL 1.0",
            "licence": "Open Data Commons Open Database License 1.0",
            "licence_url": "https://www.geoboundaries.org/index.html#usage",
            "retrieved_at_utc": retrieved_at,
        },
        "features": out_features,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(collection, separators=(",", ":")), encoding="utf-8")
    print(f"SUCCESS: Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
