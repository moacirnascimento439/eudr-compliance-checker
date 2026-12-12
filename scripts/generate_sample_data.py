"""Generate a small synthetic dataset for demos and tests.

The plots sit near Patrocínio (MG, Brazil), in the Cerrado Mineiro coffee region, but the
geometries and alerts are invented. Each plot exercises one rule of the checker.

    python scripts/generate_sample_data.py
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "sample"
LON0, LAT0 = -46.99, -18.94
CELL = 0.01  # ~1 km


def rect(x0: float, y0: float, x1: float, y1: float) -> list:
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


def cell(col: int, row: int, margin: float = 0.001) -> tuple[float, float, float, float]:
    x0 = LON0 + col * (CELL + 0.002)
    y0 = LAT0 - row * (CELL + 0.002)
    return x0 + margin, y0 + margin, x0 + CELL - margin, y0 + CELL - margin


def feature(geometry: dict, **props) -> dict:
    return {"type": "Feature", "properties": props, "geometry": geometry}


def poly(coords: list) -> dict:
    return {"type": "Polygon", "coordinates": coords}


def build() -> tuple[dict, dict]:
    plots, alerts = [], []

    def add_plot(pid, geom, note):
        plots.append(feature(geom, plot_id=pid, supplier="Demo Coffee Co-op", note=note))

    def add_alert(aid, coords, detected_on):
        alerts.append(feature(poly(coords), alert_id=aid, detected_on=detected_on))

    # FAZ-001 — no alerts at all → CLEAR
    x0, y0, x1, y1 = cell(0, 0)
    add_plot("FAZ-001", poly(rect(x0, y0, x1, y1)), "no deforestation")

    # FAZ-002 — clearing in 2019, before the cut-off → CLEAR
    x0, y0, x1, y1 = cell(1, 0)
    add_plot("FAZ-002", poly(rect(x0, y0, x1, y1)), "clearing before 2020 cut-off")
    add_alert("A-2019-01", rect(x0 + 0.002, y0 + 0.002, x0 + 0.005, y0 + 0.005), "2019-08-15")

    # FAZ-003 — large clearing in 2022 → FLAGGED
    x0, y0, x1, y1 = cell(2, 0)
    add_plot("FAZ-003", poly(rect(x0, y0, x1, y1)), "large clearing after cut-off")
    add_alert("A-2022-01", rect(x0 + 0.001, y0 + 0.001, x0 + 0.004, y0 + 0.006), "2022-09-03")

    # FAZ-004 — two overlapping alerts (2021, 2023); overlap must be counted once → FLAGGED
    x0, y0, x1, y1 = cell(0, 1)
    add_plot("FAZ-004", poly(rect(x0, y0, x1, y1)), "overlapping alerts")
    add_alert("A-2021-01", rect(x0 + 0.002, y0 + 0.002, x0 + 0.005, y0 + 0.005), "2021-07-20")
    add_alert("A-2023-01", rect(x0 + 0.003, y0 + 0.003, x0 + 0.006, y0 + 0.006), "2023-05-11")

    # FAZ-005 — thin sliver on the boundary (~0.03 ha inside the plot) → REVIEW
    x0, y0, x1, y1 = cell(1, 1)
    add_plot("FAZ-005", poly(rect(x0, y0, x1, y1)), "boundary sliver")
    add_alert("A-2022-02", rect(x1 - 0.000005, y0 + 0.003, x1 + 0.0005, y0 + 0.0085), "2022-02-01")

    # FAZ-006 — clearing right next to the plot, not touching it → CLEAR
    x0, y0, x1, y1 = cell(2, 1)
    add_plot("FAZ-006", poly(rect(x0, y0, x1, y1)), "neighbouring clearing only")
    add_alert("A-2024-01", rect(x1 + 0.0002, y0, x1 + 0.0009, y0 + 0.004), "2024-10-30")

    # FAZ-007 — MultiPolygon farm; one of its two parcels was cleared in 2025 → FLAGGED
    x0, y0, x1, y1 = cell(0, 2)
    xm = (x0 + x1) / 2
    add_plot(
        "FAZ-007",
        {"type": "MultiPolygon", "coordinates": [rect(x0, y0, xm - 0.0005, y1), rect(xm + 0.0005, y0, x1, y1)]},
        "two parcels",
    )
    add_alert("A-2025-01", rect(xm + 0.001, y0 + 0.001, xm + 0.003, y0 + 0.003), "2025-03-14")

    # FAZ-008 — self-intersecting "bow-tie" polygon; repaired automatically, no alerts → CLEAR
    x0, y0, x1, y1 = cell(1, 2)
    add_plot(
        "FAZ-008",
        poly([[[x0, y0], [x1, y1], [x1, y0], [x0, y1], [x0, y0]]]),
        "invalid geometry, repaired",
    )

    fc = lambda feats: {"type": "FeatureCollection", "features": feats}  # noqa: E731
    return fc(plots), fc(alerts)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    plots, alerts = build()
    (OUT / "supplier_plots.geojson").write_text(json.dumps(plots, indent=2), encoding="utf-8")
    (OUT / "deforestation_alerts.geojson").write_text(json.dumps(alerts, indent=2), encoding="utf-8")
    print(f"Wrote {len(plots['features'])} plots and {len(alerts['features'])} alerts to {OUT}")
