"""Command-line tools.

    python -m app.cli load-alerts ../data/sample/deforestation_alerts.geojson \
        --source SAMPLE --date-field detected_on --id-field alert_id
"""

import argparse
import json
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from app.config import settings
from app.ingest import load_alerts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    load = sub.add_parser("load-alerts", help="Load deforestation polygons from a GeoJSON file")
    load.add_argument("path", type=Path)
    load.add_argument("--source", required=True, help="Dataset name, e.g. PRODES or MAPBIOMAS")
    group = load.add_mutually_exclusive_group(required=True)
    group.add_argument("--date-field", help="Attribute holding an ISO date (YYYY-MM-DD)")
    group.add_argument("--year-field", help="Attribute holding the detection year")
    load.add_argument("--id-field", help="Attribute holding the dataset's own id")

    args = parser.parse_args(argv)

    data = json.loads(args.path.read_text(encoding="utf-8"))
    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
        loaded, skipped = load_alerts(
            conn, data, args.source, args.date_field, args.year_field, args.id_field
        )
    print(f"Loaded {loaded} alerts from {args.path.name} (source={args.source}).")
    for msg in skipped[:20]:
        print(f"  skipped {msg}", file=sys.stderr)
    if len(skipped) > 20:
        print(f"  ... and {len(skipped) - 20} more skipped", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
