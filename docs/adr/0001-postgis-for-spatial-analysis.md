# ADR 0001: Run the spatial analysis in PostGIS

**Status:** accepted

## Context

Each analysis intersects up to thousands of supplier plots with a reference layer that can hold hundreds of thousands of deforestation polygons (a single Brazilian biome in PRODES is already large). Options considered:

1. Load everything into Python (Shapely/GeoPandas) and intersect in memory.
2. Keep the data in PostgreSQL + PostGIS and run the analysis in SQL.

## Decision

Use PostGIS. The reference layer lives in the database with a GiST index. The analysis runs as a set-based SQL statement.

## Consequences

- The reference layer is loaded once and indexed, so it is never re-read on each request. The spatial index means a plot is only compared with nearby alerts.
- Plots, results and alerts share one transactional store, which gives a natural audit trail.
- Shapely is still used, but only for fast upload validation, where good error messages matter more than throughput.
- The team needs to be comfortable with spatial SQL; the key query is documented in `docs/architecture.md`.
