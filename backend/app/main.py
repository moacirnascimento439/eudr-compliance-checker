import json
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analysis import get_alerts_geojson, get_geojson, get_summary, list_analyses, run_analysis
from app.config import settings
from app.db import close_pool, get_conn, get_pool
from app.geo import parse_feature_collection
from app.schemas import AnalysisListItem, AnalysisSummary, DatasetSummary, UploadError


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_pool()
    yield
    close_pool()


app = FastAPI(
    title="EUDR Compliance Checker",
    version="0.1.0",
    description=(
        "Screens supplier farm plots against public deforestation data to support "
        "EU Deforestation Regulation (EUDR) due diligence. Screening tool only — not legal advice."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
def health(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    version = conn.execute("SELECT postgis_lib_version() AS v").fetchone()["v"]
    return {"status": "ok", "postgis": version}


@app.get("/datasets/deforestation", response_model=DatasetSummary, tags=["datasets"])
def deforestation_dataset(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Which reference datasets are loaded, and which period they cover."""
    rows = conn.execute(
        """
        SELECT source, count(*) AS alerts,
               min(detected_on) AS first_detected_on, max(detected_on) AS last_detected_on
        FROM deforestation_alerts GROUP BY source ORDER BY source
        """
    ).fetchall()
    return {"sources": rows}


@app.post(
    "/analyses",
    response_model=AnalysisSummary,
    status_code=201,
    responses={422: {"model": UploadError}, 413: {"model": UploadError}},
    tags=["analyses"],
)
def create_analysis(
    file: UploadFile = File(..., description="GeoJSON FeatureCollection of supplier plots"),
    name: str | None = Form(None),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Upload supplier plots and check each one for deforestation after the EUDR cut-off."""
    # Sync endpoint on purpose: FastAPI runs it in a thread pool, so the blocking
    # database work does not stall the event loop.
    raw = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        return JSONResponse(
            status_code=413,
            content={"detail": "File too large", "errors": [f"Limit is {settings.max_upload_mb} MB."]},
        )

    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid file", "errors": ["File is not valid JSON/GeoJSON."]},
        )

    parsed = parse_feature_collection(data, settings.max_features)
    if parsed.errors:
        return JSONResponse(
            status_code=422,
            content={"detail": "Validation failed", "errors": parsed.errors},
        )

    analysis_id = run_analysis(
        conn,
        name=name or file.filename or "Untitled analysis",
        plots=parsed.plots,
        cutoff=settings.eudr_cutoff_date,
        tolerance_ha=settings.review_tolerance_ha,
    )
    summary = get_summary(conn, analysis_id)
    return {**summary, "warnings": parsed.warnings}


@app.get("/analyses", response_model=list[AnalysisListItem], tags=["analyses"])
def recent_analyses(limit: int = Query(20, ge=1, le=100), conn: psycopg.Connection = Depends(get_conn)):
    """Most recent analyses first."""
    return list_analyses(conn, limit)


@app.get("/analyses/{analysis_id}", response_model=AnalysisSummary, tags=["analyses"])
def read_analysis(analysis_id: UUID, conn: psycopg.Connection = Depends(get_conn)):
    summary = get_summary(conn, analysis_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return summary


@app.get("/analyses/{analysis_id}/plots.geojson", tags=["analyses"])
def read_analysis_geojson(analysis_id: UUID, conn: psycopg.Connection = Depends(get_conn)):
    """Plots with their results as GeoJSON — ready for a web map, QGIS or an audit file."""
    fc = get_geojson(conn, analysis_id)
    if fc is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return JSONResponse(content=fc, media_type="application/geo+json")


@app.get("/analyses/{analysis_id}/alerts.geojson", tags=["analyses"])
def read_analysis_alerts(analysis_id: UUID, conn: psycopg.Connection = Depends(get_conn)):
    """Deforestation alerts touching the analysed plots, marked as before/after the cut-off."""
    fc = get_alerts_geojson(conn, analysis_id)
    if fc is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return JSONResponse(content=fc, media_type="application/geo+json")
