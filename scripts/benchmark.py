"""Measure analysis throughput on a synthetic dataset.

Generates N random alerts and M random plots inside a ~110 x 110 km box, then times the
analysis step (insert + spatial overlap + classification). Uses a separate source label
and deletes everything it created, so it is safe to run on a dev database.

    cd backend && python ../scripts/benchmark.py --alerts 20000 --plots 1000
"""

import argparse
import random
import statistics
import time

import psycopg
from psycopg.rows import dict_row

from app.analysis import run_analysis
from app.config import settings
from app.geo import ParsedPlot
from app.ingest import load_alerts

BOX = (-48.0, -19.5, -47.0, -18.5)  # lon/lat bounds


def random_rect(rng: random.Random, min_size: float, max_size: float) -> dict:
    w, h = rng.uniform(min_size, max_size), rng.uniform(min_size, max_size)
    x0 = rng.uniform(BOX[0], BOX[2] - w)
    y0 = rng.uniform(BOX[1], BOX[3] - h)
    ring = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h], [x0, y0]]
    return {"type": "Polygon", "coordinates": [ring]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--alerts", type=int, default=20000)
    parser.add_argument("--plots", type=int, default=1000)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()

    rng = random.Random(42)
    alerts = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": f"B{i}", "d": f"{rng.randint(2016, 2025)}-06-01"},
                "geometry": random_rect(rng, 0.0005, 0.004),  # ~0.3 to 20 ha
            }
            for i in range(args.alerts)
        ],
    }
    plots = [
        ParsedPlot(f"BENCH-{i}", random_rect(rng, 0.003, 0.02), {})  # ~10 to 500 ha
        for i in range(args.plots)
    ]

    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
        conn.execute("DELETE FROM deforestation_alerts WHERE source = 'BENCHMARK'")
        load_alerts(conn, alerts, source="BENCHMARK", date_field="d", id_field="id")
        conn.execute("ANALYZE deforestation_alerts")
        conn.commit()

        timings, ids = [], []
        for _ in range(args.runs):
            start = time.perf_counter()
            ids.append(run_analysis(conn, "benchmark", plots, settings.eudr_cutoff_date, 0.1))
            timings.append(time.perf_counter() - start)

        flagged = conn.execute(
            "SELECT count(*) AS n FROM plots WHERE analysis_id = %s AND status <> 'CLEAR'", (ids[-1],)
        ).fetchone()["n"]

        conn.execute("DELETE FROM analyses WHERE name = 'benchmark'")
        conn.execute("DELETE FROM deforestation_alerts WHERE source = 'BENCHMARK'")
        conn.commit()

    median = statistics.median(timings)
    print(f"{args.plots} plots vs {args.alerts} alerts — median {median:.2f}s over {args.runs} runs "
          f"({args.plots / median:,.0f} plots/s); {flagged} plots with post-cut-off overlap")


if __name__ == "__main__":
    main()
