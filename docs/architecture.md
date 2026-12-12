# Architecture

## Components

```mermaid
flowchart TB
    subgraph Client
        C1[curl / scripts]
        C2[Web app - planned]
    end
    subgraph API["FastAPI (backend/app)"]
        M[main.py - HTTP layer]
        G[geo.py - upload validation]
        A[analysis.py - spatial SQL]
        I[ingest.py - reference data loader]
        CLI[cli.py]
    end
    DB[(PostgreSQL 16 + PostGIS 3.4)]

    C1 & C2 --> M
    M --> G
    M --> A
    CLI --> I
    A --> DB
    I --> DB
```

| Module | Responsibility |
|---|---|
| `main.py` | Routes, request limits, error responses |
| `geo.py` | Parses the uploaded FeatureCollection and collects every validation error before any database work |
| `analysis.py` | Stores the plots, runs the overlap query and classifies each plot in one transaction |
| `ingest.py` / `cli.py` | Loads deforestation polygons from public datasets (upsert by `source` + `source_id`) |
| `db.py` | Connection pool |

## Data model

```mermaid
erDiagram
    ANALYSES ||--o{ PLOTS : contains
    ANALYSES {
        uuid id
        text name
        date cutoff_date
        numeric tolerance_ha
    }
    PLOTS {
        uuid id
        text external_id
        jsonb properties
        geometry geom "MultiPolygon, 4326"
        numeric area_ha
        numeric overlap_ha
        text status "CLEAR | REVIEW | FLAGGED"
    }
    DEFORESTATION_ALERTS {
        bigint id
        text source
        date detected_on
        geometry geom "MultiPolygon, 4326"
    }
```

Each analysis stores its own `cutoff_date` and `tolerance_ha`. Old results stay reproducible after the configuration changes, which matters for an audit trail.

## Request flow: `POST /analyses`

```mermaid
sequenceDiagram
    participant U as Client
    participant API as FastAPI
    participant DB as PostGIS
    U->>API: GeoJSON file
    API->>API: validate all features (Shapely)
    alt validation errors
        API-->>U: 422 with every error
    else valid
        API->>DB: BEGIN; insert analysis + plots (ST_MakeValid)
        API->>DB: overlap query (GiST, &&, ST_Intersection, ST_Union)
        API->>DB: classify status; COMMIT
        API-->>U: 201 summary + per-plot results
    end
```

## The overlap query

```sql
WITH plot_overlaps AS (
    SELECT p.id,
           ST_Area(ST_CollectionExtract(ST_Union(ST_Intersection(p.geom, d.geom)), 3)::geography) / 10000 AS overlap_ha,
           count(*) AS alerts_count,
           min(d.detected_on) AS first_alert_on
    FROM plots p
    JOIN deforestation_alerts d
      ON d.geom && p.geom                -- index-backed bounding-box filter
     AND ST_Intersects(p.geom, d.geom)   -- exact test
     AND d.detected_on > :cutoff
    WHERE p.analysis_id = :analysis_id
    GROUP BY p.id
)
UPDATE plots ...
```

Why each step:

1. `&&` uses the GiST index, so only alerts whose bounding boxes touch the plot are considered.
2. Intersecting each alert with the plot *before* the union keeps the geometries small.
3. `ST_Union` merges overlapping alerts, so the same hectare is never counted twice.
4. Casting to `geography` gives areas in square metres on the WGS 84 spheroid.

## Web app (frontend/)

| Path | Responsibility |
|---|---|
| `lib/api.ts` | Typed API client; the TypeScript types mirror `backend/app/schemas.py` |
| `app/api/[...path]/route.ts` | Same-origin proxy to the FastAPI service |
| `lib/status.ts` | Status labels and colours shared by badges, table and map |
| `app/page.tsx` | Home: upload card and recent analyses |
| `app/analyses/[id]/page.tsx` | Results: loads summary, plots and alerts in parallel and owns the shared state (filters, selected plot) |
| `components/ResultsMap.tsx` | MapLibre map: basemaps, plot and alert layers, popups, highlight via feature-state |
| `components/PlotsTable.tsx` | Plots table (ordered by severity by the API); selecting a row zooms the map |

Design notes:

- **State lives in the page and flows down.** Map and table receive `selectedId` and `visibleStatuses` as props and report clicks through `onSelect`, so neither component knows about the other.
- **The map is created once.** Later changes (filter, selection, basemap) go through MapLibre's API (`setFilter`, `setFeatureState`, `setLayoutProperty`) instead of re-creating the map.
- **MapLibre's Web Worker is served from `public/vendor/`.** The library finds its worker relative to its own file, and that path no longer exists once Next.js bundles it. `scripts/copy-maplibre-worker.mjs` copies the worker on install/build, and the map registers it with `setWorkerUrl`.
- **No `innerHTML` for popups.** Plot ids come from user uploads, so popups are built with DOM nodes and `textContent`.
- **Same-origin API proxy.** `app/api/[...path]/route.ts` forwards `/api/*` to FastAPI (`API_INTERNAL_URL`, read at runtime). The browser never needs to know where the API lives, so there is no CORS setup and no URL baked into the build, and the app runs unchanged on localhost, in Docker Compose or in GitHub Codespaces. The proxy only forwards `content-type`/`accept` headers.
- **Client-side data fetching.** Pages fetch through the proxy after loading. Server-side rendering of results is a possible improvement, not needed for the MVP.
