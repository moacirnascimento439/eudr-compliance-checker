"""Core spatial analysis: overlap of supplier plots with post-cut-off deforestation.

The heavy lifting is done inside PostGIS, which uses the GiST indexes to find candidate
alerts quickly (bounding-box test `&&`) before computing exact intersections.
"""

import json
from datetime import date
from uuid import UUID

import psycopg

from app.geo import ParsedPlot

INSERT_PLOT_SQL = """
INSERT INTO plots (analysis_id, external_id, properties, geom)
VALUES (
    %(analysis_id)s,
    %(external_id)s,
    %(properties)s::jsonb,
    ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(geometry)s), 4326)), 3))
)
"""

# 1. For each plot, intersect it with every alert detected after the cut-off.
# 2. Union those pieces before measuring, so overlapping alerts are not counted twice.
# 3. Measure on the spheroid (geography) to get real hectares, not square degrees.
OVERLAP_SQL = """
WITH plot_overlaps AS (
    SELECT
        p.id,
        ST_Area(
            ST_CollectionExtract(ST_Union(ST_Intersection(p.geom, d.geom)), 3)::geography
        ) / 10000.0                 AS overlap_ha,
        count(*)                    AS alerts_count,
        min(d.detected_on)          AS first_alert_on
    FROM plots p
    JOIN deforestation_alerts d
      ON d.geom && p.geom
     AND ST_Intersects(p.geom, d.geom)
     AND d.detected_on > %(cutoff)s
    WHERE p.analysis_id = %(analysis_id)s
    GROUP BY p.id
)
UPDATE plots p
SET area_ha        = ST_Area(p.geom::geography) / 10000.0,
    overlap_ha     = COALESCE(o.overlap_ha, 0),
    alerts_count   = COALESCE(o.alerts_count, 0),
    first_alert_on = o.first_alert_on
FROM plots p2
LEFT JOIN plot_overlaps o ON o.id = p2.id
WHERE p.id = p2.id
  AND p.analysis_id = %(analysis_id)s
"""

STATUS_SQL = """
UPDATE plots
SET overlap_pct = CASE WHEN area_ha > 0 THEN 100.0 * overlap_ha / area_ha ELSE 0 END,
    status = CASE
        WHEN overlap_ha = 0                  THEN 'CLEAR'
        WHEN overlap_ha <= %(tolerance)s     THEN 'REVIEW'
        ELSE                                      'FLAGGED'
    END
WHERE analysis_id = %(analysis_id)s
"""


def run_analysis(
    conn: psycopg.Connection,
    name: str,
    plots: list[ParsedPlot],
    cutoff: date,
    tolerance_ha: float,
) -> UUID:
    """Store a batch of plots and classify each one. Runs in a single transaction."""
    with conn.transaction():
        analysis_id = conn.execute(
            "INSERT INTO analyses (name, cutoff_date, tolerance_ha) VALUES (%s, %s, %s) RETURNING id",
            (name, cutoff, tolerance_ha),
        ).fetchone()["id"]

        with conn.cursor() as cur:
            cur.executemany(
                INSERT_PLOT_SQL,
                [
                    {
                        "analysis_id": analysis_id,
                        "external_id": p.external_id,
                        "properties": json.dumps(p.properties),
                        "geometry": json.dumps(p.geometry),
                    }
                    for p in plots
                ],
            )

        params = {"analysis_id": analysis_id, "cutoff": cutoff, "tolerance": tolerance_ha}
        conn.execute(OVERLAP_SQL, params)
        conn.execute(STATUS_SQL, params)

    return analysis_id


def get_summary(conn: psycopg.Connection, analysis_id: UUID) -> dict | None:
    analysis = conn.execute(
        "SELECT id, name, cutoff_date, tolerance_ha, created_at FROM analyses WHERE id = %s",
        (analysis_id,),
    ).fetchone()
    if analysis is None:
        return None

    totals = conn.execute(
        """
        SELECT count(*)                                   AS plots,
               count(*) FILTER (WHERE status = 'CLEAR')   AS clear,
               count(*) FILTER (WHERE status = 'REVIEW')  AS review,
               count(*) FILTER (WHERE status = 'FLAGGED') AS flagged,
               COALESCE(sum(area_ha), 0)                  AS total_area_ha,
               COALESCE(sum(overlap_ha), 0)               AS total_overlap_ha
        FROM plots WHERE analysis_id = %s
        """,
        (analysis_id,),
    ).fetchone()

    plots = conn.execute(
        """
        SELECT external_id, status, area_ha, overlap_ha, overlap_pct, alerts_count, first_alert_on
        FROM plots WHERE analysis_id = %s
        ORDER BY CASE status WHEN 'FLAGGED' THEN 0 WHEN 'REVIEW' THEN 1 ELSE 2 END, external_id
        """,
        (analysis_id,),
    ).fetchall()

    return {**analysis, "totals": totals, "plots": plots}


def list_analyses(conn: psycopg.Connection, limit: int) -> list[dict]:
    return conn.execute(
        """
        SELECT a.id, a.name, a.created_at,
               count(p.id)                                  AS plots,
               count(p.id) FILTER (WHERE p.status = 'FLAGGED') AS flagged,
               count(p.id) FILTER (WHERE p.status = 'REVIEW')  AS review
        FROM analyses a
        LEFT JOIN plots p ON p.analysis_id = a.id
        GROUP BY a.id
        ORDER BY a.created_at DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()


def get_alerts_geojson(conn: psycopg.Connection, analysis_id: UUID) -> dict | None:
    """Alerts touching any plot of the analysis — before and after the cut-off — for map context."""
    analysis = conn.execute("SELECT cutoff_date FROM analyses WHERE id = %s", (analysis_id,)).fetchone()
    if analysis is None:
        return None
    return conn.execute(
        """
        WITH hits AS (
            SELECT DISTINCT d.id, d.source, d.source_id, d.detected_on, d.geom
            FROM deforestation_alerts d
            JOIN plots p ON d.geom && p.geom AND ST_Intersects(d.geom, p.geom)
            WHERE p.analysis_id = %(id)s
        )
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(geom, 7)::json,
                'properties', json_build_object(
                    'source', source,
                    'source_id', source_id,
                    'detected_on', detected_on,
                    'after_cutoff', detected_on > %(cutoff)s
                )
            ) ORDER BY detected_on), '[]'::json)
        ) AS fc
        FROM hits
        """,
        {"id": analysis_id, "cutoff": analysis["cutoff_date"]},
    ).fetchone()["fc"]


def get_geojson(conn: psycopg.Connection, analysis_id: UUID) -> dict | None:
    row = conn.execute(
        """
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(geom, 7)::json,
                'properties', properties || jsonb_build_object(
                    'external_id', external_id,
                    'status', status,
                    'area_ha', round(area_ha, 4),
                    'overlap_ha', round(overlap_ha, 4),
                    'overlap_pct', round(overlap_pct, 3),
                    'alerts_count', alerts_count,
                    'first_alert_on', first_alert_on
                )
            ) ORDER BY external_id), '[]'::json)
        ) AS fc
        FROM plots WHERE analysis_id = %s
        """,
        (analysis_id,),
    ).fetchone()
    exists = conn.execute("SELECT 1 FROM analyses WHERE id = %s", (analysis_id,)).fetchone()
    return row["fc"] if exists else None
