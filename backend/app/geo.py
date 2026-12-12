"""Parsing and validation of supplier plot uploads (GeoJSON).

Validation happens here, before anything touches the database, so that the API can
return every problem in the file at once instead of failing on the first bad feature.
"""

from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import shape
from shapely.validation import explain_validity, make_valid

ACCEPTED_TYPES = {"Polygon", "MultiPolygon"}
ID_KEYS = ("external_id", "plot_id", "car", "cod_imovel", "id")


@dataclass
class ParsedPlot:
    external_id: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


@dataclass
class ParseResult:
    plots: list[ParsedPlot] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _external_id(feature: dict[str, Any], index: int) -> str:
    props = feature.get("properties") or {}
    for key in ID_KEYS:
        value = props.get(key)
        if value not in (None, ""):
            return str(value)
    if feature.get("id") not in (None, ""):
        return str(feature["id"])
    return f"plot-{index + 1}"


def _coords_in_range(geom) -> bool:
    minx, miny, maxx, maxy = geom.bounds
    return -180 <= minx <= maxx <= 180 and -90 <= miny <= maxy <= 90


def parse_feature_collection(data: Any, max_features: int) -> ParseResult:
    result = ParseResult()

    if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
        result.errors.append("File must be a GeoJSON FeatureCollection.")
        return result

    features = data.get("features")
    if not isinstance(features, list) or not features:
        result.errors.append("FeatureCollection has no features.")
        return result
    if len(features) > max_features:
        result.errors.append(f"Too many features: {len(features)} (limit is {max_features}).")
        return result

    seen_ids: set[str] = set()
    for i, feature in enumerate(features):
        label = f"Feature #{i + 1}"
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            result.errors.append(f"{label}: not a GeoJSON Feature.")
            continue

        geometry = feature.get("geometry")
        gtype = (geometry or {}).get("type")
        if gtype not in ACCEPTED_TYPES:
            result.errors.append(
                f"{label}: geometry type {gtype!r} not supported; use Polygon or MultiPolygon."
            )
            continue

        try:
            geom = shape(geometry)
        except Exception as exc:  # malformed coordinates
            result.errors.append(f"{label}: could not read geometry ({exc}).")
            continue

        if geom.is_empty:
            result.errors.append(f"{label}: geometry is empty.")
            continue
        # Measure the repaired shape: a self-intersecting "bow-tie" reports area 0 otherwise.
        if make_valid(geom).area == 0:
            result.errors.append(f"{label}: polygon has zero area.")
            continue
        if not _coords_in_range(geom):
            result.errors.append(
                f"{label}: coordinates out of range; expected WGS 84 longitude/latitude (EPSG:4326)."
            )
            continue

        external_id = _external_id(feature, i)
        if external_id in seen_ids:
            result.errors.append(f"{label}: duplicate plot id {external_id!r}.")
            continue
        seen_ids.add(external_id)

        if not geom.is_valid:
            # Repairable (e.g. self-intersection): PostGIS ST_MakeValid fixes it on insert.
            result.warnings.append(
                f"{label} ({external_id}): invalid geometry repaired automatically "
                f"({explain_validity(geom)})."
            )

        result.plots.append(
            ParsedPlot(
                external_id=external_id,
                geometry=geometry,
                properties=feature.get("properties") or {},
            )
        )

    return result
