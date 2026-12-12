# EUDR Compliance Checker

**Screens supplier farm plots against public deforestation data to support EU Deforestation Regulation (EUDR) due diligence.**

Upload the polygons of the farms you buy from, in the web app or through the REST API. For each plot you get whether deforestation was detected after the EUDR cut-off date (31 Dec 2020), how many hectares are affected, and since when. The results are shown on a map and can be exported as GeoJSON for audit files.

![CI](https://github.com/moacirnascimento439/eudr-compliance-checker/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue) ![TypeScript](https://img.shields.io/badge/TypeScript-Next.js-3178c6) ![PostGIS](https://img.shields.io/badge/PostGIS-3.4-336791) ![License](https://img.shields.io/badge/license-MIT-green)

![Results page: summary tiles, map of plots coloured by status with deforestation polygons, and the plots table](docs/screenshots/results.png)

> ⚠️ Screening tool for portfolio and learning purposes. Not legal advice and not a substitute for a full EUDR due diligence statement.

---

## The problem

From **30 December 2026**, companies placing cattle, cocoa, coffee, palm oil, rubber, soy or wood products on the EU market must show that those products don't come from land deforested after 2020. They also have to provide the **geolocation of every plot of land** where the products were produced ([Regulation (EU) 2023/1115](https://environment.ec.europa.eu/topics/forests/deforestation_en)).

For an exporter buying from hundreds of farms, checking each farm by hand in a GIS tool is slow and error-prone. This project automates the first screening step. It cross-checks every supplier plot against public deforestation maps and flags the ones that need attention.

## What it does

| Status | Meaning | Typical action |
|---|---|---|
| `CLEAR` | No post-cut-off deforestation found in the loaded datasets | Keep evidence, proceed |
| `REVIEW` | Overlap at or below the tolerance (default 0.1 ha), usually boundary noise between datasets | Analyst checks imagery |
| `FLAGGED` | Overlap above the tolerance | Investigate / exclude supplier plot |

Results on the bundled sample dataset (8 synthetic plots near Patrocínio, MG, in Brazil's Cerrado Mineiro coffee region):

| Plot | Scenario | Status | Overlap |
|---|---|---|---|
| FAZ-003 | Large clearing in 2022 | FLAGGED | 17.49 ha |
| FAZ-004 | Two overlapping alerts (2021, 2023), counted once | FLAGGED | 16.32 ha |
| FAZ-007 | One parcel of a two-parcel farm cleared in 2025 | FLAGGED | 4.66 ha |
| FAZ-005 | Thin sliver on the boundary | REVIEW | 0.03 ha |
| FAZ-002 | Clearing in 2019 (before the cut-off) | CLEAR | 0 |
| FAZ-006 | Clearing next door, not touching the plot | CLEAR | 0 |
| FAZ-008 | Self-intersecting polygon, repaired automatically | CLEAR | 0 |
| FAZ-001 | No alerts | CLEAR | 0 |

## Performance

Measured with `scripts/benchmark.py` on synthetic data (random rectangles), 2 vCPU, PostGIS 3.4:

| Supplier plots | Deforestation polygons | Analysis time (insert + overlap + classify) |
|---|---|---|
| 1,000 | 20,000 | 0.13 s |
| 5,000 | 100,000 | 2.3 s |

Real datasets have more complex polygons, so expect higher times. Run `make bench` to measure on your machine.

## Architecture

```mermaid
flowchart LR
    U[Exporter / analyst] --> WEB[Next.js + MapLibre]
    WEB -- /api proxy --> API[FastAPI]
    API -- validate --> V[Shapely validation]
    API -- SQL --> DB[(PostgreSQL + PostGIS)]
    L[CLI loader] -- PRODES / MapBiomas GeoJSON --> DB
    DB -- JSON summary / GeoJSON --> API
```

- **Validation first:** the API checks the whole file and returns *every* problem at once (wrong geometry type, projected coordinates, duplicate ids...). Repairable geometries are fixed with `ST_MakeValid` and reported as warnings.
- **Spatial work in the database:** GiST indexes and a bounding-box pre-filter (`&&`) narrow down the candidate alerts before exact intersections are computed.
- **Correct hectares:** areas are measured on the spheroid (`::geography`), not in square degrees.
- **No double counting:** intersections with overlapping alerts are unioned before they are measured.
- **Same-origin proxy:** the browser only talks to the web app; `/api/*` is forwarded to FastAPI by a Next.js route handler. The API address is read at runtime, so the same build runs on localhost, Docker, Codespaces or a custom domain.
- **Web app:** Next.js (App Router) + TypeScript + MapLibre GL. Selecting a plot on the map or in the table highlights it in both. Status filters apply to both views, and plot ids from uploads are rendered without `innerHTML` to avoid XSS.

More detail in [docs/architecture.md](docs/architecture.md) and the decision records in [docs/adr](docs/adr).

## Quick start

The only requirement is **Docker** ([Docker Desktop](https://www.docker.com/products/docker-desktop/) on Windows/macOS).

| Where | How |
|---|---|
| **Windows** | Double-click **`start.bat`**. It starts everything, loads the sample data and opens the browser. `stop.bat` stops it. |
| **macOS / Linux** | `docker compose up -d --build`, then open http://localhost:3000 |
| **In the browser, nothing to install** | [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/moacirnascimento439/eudr-compliance-checker) (the web app opens automatically when it is ready) |

Then click **Try with sample data**. The sample deforestation alerts are loaded automatically on start. Interactive API docs are at http://localhost:8000/docs.

### Development mode (live reload)

```bash
docker compose up -d db
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m app.cli load-alerts ../data/sample/deforestation_alerts.geojson --source SAMPLE --date-field detected_on --id-field alert_id
uvicorn app.main:app --reload                 # API on :8000

cd frontend && npm install && npm run dev     # web app on :3000, proxies /api to :8000
```

## API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/analyses` | Upload a GeoJSON FeatureCollection (`file`, optional `name`) and get the classified results |
| `GET` | `/analyses` | Recent analyses with counts (`?limit=`) |
| `GET` | `/analyses/{id}` | Summary and per-plot results |
| `GET` | `/analyses/{id}/plots.geojson` | Plots with results as GeoJSON (original attributes kept) |
| `GET` | `/analyses/{id}/alerts.geojson` | Deforestation polygons touching the plots, marked before/after the cut-off |
| `GET` | `/datasets/deforestation` | Loaded reference datasets and the period they cover |
| `GET` | `/health` | API and PostGIS status |

```bash
curl -F file=@data/sample/supplier_plots.geojson -F name="Q4 suppliers" localhost:8000/analyses
```

```json
{
  "totals": { "plots": 8, "clear": 4, "review": 1, "flagged": 3, "total_overlap_ha": 38.5 },
  "plots": [
    { "external_id": "FAZ-003", "status": "FLAGGED", "area_ha": 74.62, "overlap_ha": 17.49,
      "overlap_pct": 23.437, "alerts_count": 1, "first_alert_on": "2022-09-03" }
  ]
}
```

Plot ids come from the `external_id`, `plot_id`, `car` or `cod_imovel` property, or from the feature `id`.

## Using real data

See [docs/data-sources.md](docs/data-sources.md) for how to load Brazil's PRODES (INPE) and MapBiomas Alerta data:

```bash
ogr2ogr -f GeoJSON -t_srs EPSG:4326 prodes.geojson yearly_deforestation.shp
python -m app.cli load-alerts prodes.geojson --source PRODES --year-field <year attribute>
```

## Project structure

```
backend/    FastAPI app (app/), tests (tests/), Dockerfile
frontend/   Next.js web app: app/ (pages), components/, lib/ (API client, helpers)
db/init/    SQL schema, applied automatically by the PostGIS container
data/sample Synthetic plots and alerts used by the demo and the tests
scripts/    Sample-data generator and benchmark
docs/       Architecture, decision records (ADRs), data sources, screenshots
```

## Tests

```bash
docker compose up -d db
cd backend && pip install -r requirements-dev.txt && python -m pytest -v
cd frontend && npm install && npm run lint && npm run typecheck && npm run build
```

The backend tests create and use a separate `eudr_test` database (override with `TEST_DATABASE_URL`), so running them never touches your dev data. They cover upload validation (unit) and integration against a real PostGIS instance: every sample scenario, the cut-off rule, union of overlapping alerts, tolerance, GeoJSON export, listing and error handling. CI runs lint, tests, type checks, production builds and both Docker builds on every push.

## Limitations

- The result is only as good as the reference data. A `CLEAR` means "nothing found in the loaded datasets", not proof of compliance.
- Detection date ≠ clearing date. Yearly products are mapped conservatively (see [ADR 0002](docs/adr/0002-cutoff-and-status-rules.md)).
- EUDR also covers forest *degradation* and legality of production; this tool only screens for deforestation.
- Point geolocation (allowed for small plots) is not supported yet; uploads must be polygons.

## Roadmap

- [x] PostGIS schema, loader CLI, overlap analysis, REST API, tests, CI
- [x] Web app (Next.js + TypeScript + MapLibre): upload, map with results, filters, export
- [ ] Authentication and per-company data separation
- [ ] Background processing with a job queue for large uploads
- [ ] End-to-end browser tests (Playwright) in CI
- [ ] Cloud deployment (Azure Container Apps + managed PostgreSQL) with infrastructure as code
- [ ] PDF evidence report per analysis
- [ ] Point geolocation for small plots, plus a buffer-based "nearby clearing" warning

## Author

**Moacir Nascimento**: backend developer (Python, SQL, geospatial data).
[LinkedIn](#) · [GitHub](https://github.com/moacirnascimento439)
