import json
import os
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data" / "sample"
SCHEMA = ROOT / "db" / "init" / "001_schema.sql"

# Tests run against a separate database, created on demand, so they never wipe dev data.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/eudr_test"
)
# The app reads its settings at import time: point it at the test database first.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def _ensure_test_database() -> bool:
    """Create the test database if needed. Returns False when PostgreSQL is unreachable."""
    params = conninfo_to_dict(TEST_DATABASE_URL)
    admin_url = make_conninfo(TEST_DATABASE_URL, dbname="postgres")
    try:
        with psycopg.connect(admin_url, autocommit=True, connect_timeout=2) as conn:
            exists = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (params["dbname"],)
            ).fetchone()
            if not exists:
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(params["dbname"])))
        return True
    except psycopg.OperationalError:
        return False


@pytest.fixture(scope="session")
def sample_plots() -> dict:
    return json.loads((SAMPLE / "supplier_plots.geojson").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def db():
    """A clean database with the schema and the sample deforestation alerts loaded."""
    if not _ensure_test_database():
        pytest.skip("PostgreSQL not reachable — start it with `docker compose up -d db`")

    from app.ingest import load_alerts

    with psycopg.connect(TEST_DATABASE_URL, row_factory=dict_row, autocommit=True) as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("TRUNCATE plots, analyses, deforestation_alerts RESTART IDENTITY CASCADE")
        alerts = json.loads((SAMPLE / "deforestation_alerts.geojson").read_text(encoding="utf-8"))
        load_alerts(conn, alerts, source="SAMPLE", date_field="detected_on", id_field="alert_id")
    yield TEST_DATABASE_URL


@pytest.fixture(scope="session")
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
