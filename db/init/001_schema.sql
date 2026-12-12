-- EUDR Compliance Checker — database schema
-- All geometries are stored in EPSG:4326 (WGS 84), the CRS required for EUDR geolocation data.
-- Areas are computed on the spheroid by casting to geography, so results are in real square metres.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto; -- gen_random_uuid()

-- Reference layer: deforestation polygons from public monitoring systems (PRODES, MapBiomas Alerta, ...)
CREATE TABLE IF NOT EXISTS deforestation_alerts (
    id           BIGSERIAL PRIMARY KEY,
    source       TEXT        NOT NULL,              -- e.g. 'PRODES', 'MAPBIOMAS', 'SAMPLE'
    source_id    TEXT,                              -- identifier in the original dataset
    detected_on  DATE        NOT NULL,              -- date the clearing was detected
    geom         geometry(MultiPolygon, 4326) NOT NULL,
    loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, source_id)
);

CREATE INDEX IF NOT EXISTS deforestation_alerts_geom_idx ON deforestation_alerts USING GIST (geom);
CREATE INDEX IF NOT EXISTS deforestation_alerts_detected_on_idx ON deforestation_alerts (detected_on);

-- One analysis = one uploaded batch of supplier plots checked against the reference layer
CREATE TABLE IF NOT EXISTS analyses (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          TEXT        NOT NULL,
    cutoff_date   DATE        NOT NULL,
    tolerance_ha  NUMERIC(12, 4) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS plots (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id   UUID        NOT NULL REFERENCES analyses (id) ON DELETE CASCADE,
    external_id   TEXT        NOT NULL,             -- supplier's own plot id (e.g. CAR number)
    properties    JSONB       NOT NULL DEFAULT '{}'::jsonb,
    geom          geometry(MultiPolygon, 4326) NOT NULL,
    area_ha       NUMERIC(14, 4),
    overlap_ha    NUMERIC(14, 4),
    overlap_pct   NUMERIC(7, 3),
    alerts_count  INTEGER,
    first_alert_on DATE,                            -- earliest post-cut-off detection on this plot
    status        TEXT CHECK (status IN ('CLEAR', 'REVIEW', 'FLAGGED'))
);

CREATE INDEX IF NOT EXISTS plots_analysis_idx ON plots (analysis_id);
CREATE INDEX IF NOT EXISTS plots_geom_idx ON plots USING GIST (geom);
