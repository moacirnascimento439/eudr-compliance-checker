"""Integration tests: real PostGIS, real SQL, sample dataset.

Each sample plot was built to exercise one rule (see scripts/generate_sample_data.py).
"""

import json

import pytest

EXPECTED_STATUS = {
    "FAZ-001": "CLEAR",    # no alerts
    "FAZ-002": "CLEAR",    # clearing in 2019, before the cut-off
    "FAZ-003": "FLAGGED",  # large clearing in 2022
    "FAZ-004": "FLAGGED",  # two overlapping alerts
    "FAZ-005": "REVIEW",   # thin boundary sliver below tolerance
    "FAZ-006": "CLEAR",    # clearing next door, not touching
    "FAZ-007": "FLAGGED",  # one parcel of a MultiPolygon cleared in 2025
    "FAZ-008": "CLEAR",    # invalid geometry, repaired
}


def upload(client, fc, name="test"):
    return client.post(
        "/analyses",
        files={"file": ("plots.geojson", json.dumps(fc), "application/geo+json")},
        data={"name": name},
    )


@pytest.fixture(scope="module")
def analysis(client, sample_plots):
    response = upload(client, sample_plots, name="sample")
    assert response.status_code == 201, response.text
    return response.json()


def by_id(analysis):
    return {p["external_id"]: p for p in analysis["plots"]}


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["postgis"].startswith("3.")


def test_dataset_summary(client):
    sources = client.get("/datasets/deforestation").json()["sources"]
    assert sources == [
        {"source": "SAMPLE", "alerts": 7, "first_detected_on": "2019-08-15", "last_detected_on": "2025-03-14"}
    ]


@pytest.mark.parametrize("plot_id,status", EXPECTED_STATUS.items())
def test_each_plot_gets_expected_status(analysis, plot_id, status):
    assert by_id(analysis)[plot_id]["status"] == status


def test_totals_add_up(analysis):
    t = analysis["totals"]
    assert t["plots"] == 8
    assert (t["clear"], t["review"], t["flagged"]) == (4, 1, 3)
    assert t["total_overlap_ha"] == pytest.approx(sum(p["overlap_ha"] for p in analysis["plots"]), abs=1e-3)


def test_pre_cutoff_clearing_is_ignored(analysis):
    plot = by_id(analysis)["FAZ-002"]
    assert plot["alerts_count"] == 0 and plot["overlap_ha"] == 0


def test_overlapping_alerts_are_not_double_counted(analysis):
    # Two 3x3 squares (in 0.001° units) sharing a 2x2 corner: union = 14 units, sum = 18.
    plot = by_id(analysis)["FAZ-004"]
    unit_ha = by_id(analysis)["FAZ-003"]["overlap_ha"] / 15  # FAZ-003's alert is 3x5 units
    assert plot["alerts_count"] == 2
    assert plot["overlap_ha"] == pytest.approx(14 * unit_ha, rel=0.01)
    assert plot["first_alert_on"] == "2021-07-20"


def test_review_sliver_is_below_tolerance(analysis):
    plot = by_id(analysis)["FAZ-005"]
    assert 0 < plot["overlap_ha"] <= analysis["tolerance_ha"]


def test_repaired_geometry_produces_warning(analysis):
    assert any("FAZ-008" in w for w in analysis["warnings"])
    assert by_id(analysis)["FAZ-008"]["area_ha"] > 0


def test_read_analysis_matches_creation(client, analysis):
    again = client.get(f"/analyses/{analysis['id']}").json()
    assert again["totals"] == analysis["totals"]


def test_geojson_export(client, analysis):
    response = client.get(f"/analyses/{analysis['id']}/plots.geojson")
    assert response.headers["content-type"].startswith("application/geo+json")
    fc = response.json()
    assert fc["type"] == "FeatureCollection" and len(fc["features"]) == 8
    props = {f["properties"]["external_id"]: f["properties"] for f in fc["features"]}
    assert props["FAZ-003"]["status"] == "FLAGGED"
    assert props["FAZ-003"]["supplier"] == "Demo Coffee Co-op"  # original attributes kept


def test_unknown_analysis_returns_404(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/analyses/{missing}").status_code == 404
    assert client.get(f"/analyses/{missing}/plots.geojson").status_code == 404


def test_invalid_upload_returns_all_errors(client):
    bad = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [0, 0]}},
        {"type": "Feature", "properties": {}, "geometry": None},
    ]}
    response = upload(client, bad)
    assert response.status_code == 422
    assert len(response.json()["errors"]) == 2


def test_non_json_upload_is_rejected(client):
    response = client.post("/analyses", files={"file": ("x.geojson", b"not json", "text/plain")})
    assert response.status_code == 422


def test_list_analyses_newest_first(client, analysis):
    items = client.get("/analyses").json()
    assert items[0]["id"] == analysis["id"]
    assert (items[0]["plots"], items[0]["flagged"], items[0]["review"]) == (8, 3, 1)
    assert client.get("/analyses?limit=0").status_code == 422


def test_alerts_geojson_marks_cutoff(client, analysis):
    fc = client.get(f"/analyses/{analysis['id']}/alerts.geojson").json()
    by_id = {f["properties"]["source_id"]: f["properties"] for f in fc["features"]}
    # A-2024-01 sits next to FAZ-006 without touching it, so it is not returned.
    assert set(by_id) == {"A-2019-01", "A-2021-01", "A-2022-01", "A-2022-02", "A-2023-01", "A-2025-01"}
    assert by_id["A-2019-01"]["after_cutoff"] is False
    assert by_id["A-2022-01"]["after_cutoff"] is True
