"""Unit tests for upload validation — no database needed."""

from app.geo import parse_feature_collection

SQUARE = {
    "type": "Polygon",
    "coordinates": [[[-47, -19], [-46.99, -19], [-46.99, -18.99], [-47, -18.99], [-47, -19]]],
}


def fc(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def feat(geometry, **props):
    return {"type": "Feature", "properties": props, "geometry": geometry}


def test_accepts_valid_polygon_and_reads_id():
    result = parse_feature_collection(fc(feat(SQUARE, plot_id="CAR-123")), max_features=10)
    assert result.errors == []
    assert result.plots[0].external_id == "CAR-123"


def test_falls_back_to_generated_id():
    result = parse_feature_collection(fc(feat(SQUARE)), max_features=10)
    assert result.plots[0].external_id == "plot-1"


def test_rejects_non_feature_collection():
    result = parse_feature_collection({"type": "Feature"}, max_features=10)
    assert "FeatureCollection" in result.errors[0]


def test_rejects_points():
    point = {"type": "Point", "coordinates": [-47, -19]}
    result = parse_feature_collection(fc(feat(point)), max_features=10)
    assert "not supported" in result.errors[0]


def test_rejects_projected_coordinates():
    ring = [[200000, 7900000], [201000, 7900000], [201000, 7901000], [200000, 7900000]]
    utm = {"type": "Polygon", "coordinates": [ring]}
    result = parse_feature_collection(fc(feat(utm)), max_features=10)
    assert "out of range" in result.errors[0]


def test_rejects_duplicate_ids():
    features = fc(feat(SQUARE, plot_id="A"), feat(SQUARE, plot_id="A"))
    result = parse_feature_collection(features, max_features=10)
    assert "duplicate" in result.errors[0]


def test_rejects_too_many_features():
    result = parse_feature_collection(fc(*[feat(SQUARE, plot_id=str(i)) for i in range(3)]), max_features=2)
    assert "Too many" in result.errors[0]


def test_warns_but_accepts_repairable_bowtie():
    bowtie = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}
    result = parse_feature_collection(fc(feat(bowtie, plot_id="B")), max_features=10)
    assert result.errors == []
    assert "repaired" in result.warnings[0]


def test_reports_all_errors_at_once():
    point = {"type": "Point", "coordinates": [0, 0]}
    result = parse_feature_collection(fc(feat(point), feat(None), feat(SQUARE)), max_features=10)
    assert len(result.errors) == 2
    assert len(result.plots) == 1
