"""Loading of reference deforestation data into PostGIS.

Public datasets ship in different shapes. Convert them to GeoJSON in EPSG:4326 first
(e.g. with `ogr2ogr -f GeoJSON -t_srs EPSG:4326 out.geojson input.shp`), then tell the
loader which attribute holds the detection date (or year).
"""

import json
from datetime import date
from typing import Any

import psycopg

INSERT_ALERT_SQL = """
INSERT INTO deforestation_alerts (source, source_id, detected_on, geom)
VALUES (
    %(source)s,
    %(source_id)s,
    %(detected_on)s,
    ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(geometry)s), 4326)), 3))
)
ON CONFLICT (source, source_id) DO UPDATE
SET detected_on = EXCLUDED.detected_on, geom = EXCLUDED.geom, loaded_at = now()
"""


def _detected_on(props: dict[str, Any], date_field: str | None, year_field: str | None) -> date:
    if date_field:
        raw = props.get(date_field)
        if raw in (None, ""):
            raise ValueError(f"missing date attribute {date_field!r}")
        return date.fromisoformat(str(raw)[:10])
    if year_field:
        raw = props.get(year_field)
        if raw in (None, ""):
            raise ValueError(f"missing year attribute {year_field!r}")
        # Yearly products only say "detected in year N". We use 1 January of that year,
        # so anything labelled 2021 or later is treated as after the 2020 cut-off.
        # See docs/adr/0002-cutoff-and-status-rules.md for the reasoning.
        return date(int(float(raw)), 1, 1)
    raise ValueError("either date_field or year_field is required")


def load_alerts(
    conn: psycopg.Connection,
    feature_collection: dict[str, Any],
    source: str,
    date_field: str | None = None,
    year_field: str | None = None,
    id_field: str | None = None,
) -> tuple[int, list[str]]:
    """Insert (or update) alerts. Returns (rows loaded, list of skipped-feature messages)."""
    rows, skipped = [], []
    for i, feature in enumerate(feature_collection.get("features", [])):
        props = feature.get("properties") or {}
        geometry = feature.get("geometry")
        if not geometry or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            skipped.append(f"feature #{i + 1}: not a polygon")
            continue
        try:
            detected_on = _detected_on(props, date_field, year_field)
        except ValueError as exc:
            skipped.append(f"feature #{i + 1}: {exc}")
            continue
        source_id = props.get(id_field) if id_field else feature.get("id")
        rows.append(
            {
                "source": source,
                "source_id": str(source_id if source_id not in (None, "") else i + 1),
                "detected_on": detected_on,
                "geometry": json.dumps(geometry),
            }
        )

    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(INSERT_ALERT_SQL, rows)
    return len(rows), skipped
