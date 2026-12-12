#!/usr/bin/env python3
"""Rebuild prototype named styles in an existing site-briefing GeoPackage."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

try:
    from prototypes.site_briefing import add_layer_styles, add_planit_style, initialise_metadata
except ModuleNotFoundError:  # direct `python prototypes/restyle_geopackage.py`
    from site_briefing import add_layer_styles, add_planit_style, initialise_metadata


def geometry_family(name: str) -> str:
    upper = name.upper()
    if "POLYGON" in upper:
        return "polygon"
    if "LINESTRING" in upper:
        return "line"
    if "POINT" in upper:
        return "point"
    raise ValueError(f"Unsupported GeoPackage geometry type: {name}")


def restyle(path: Path) -> int:
    if not path.is_file():
        raise FileNotFoundError(path)
    updated = 0
    with sqlite3.connect(path) as connection:
        initialise_metadata(connection)
        layers = connection.execute(
            "SELECT table_name, geometry_type_name FROM gpkg_geometry_columns ORDER BY table_name"
        ).fetchall()
        for layer, geometry_type in layers:
            if layer == "planit_applications":
                add_planit_style(connection, layer)
                updated += 1
                continue
            source_row = connection.execute(
                """SELECT style_name, raw_style_json FROM gdq_style_catalogue
                   WHERE layer_name = ? AND provenance = 'source_platform'
                   LIMIT 1""",
                (layer,),
            ).fetchone()
            if source_row is None:
                continue
            style_name, raw_json = source_row
            prefix = "source__planning_data__"
            if not style_name.startswith(prefix):
                continue
            dataset = style_name.removeprefix(prefix)
            paint = json.loads(raw_json) if raw_json else {}
            add_layer_styles(
                connection,
                layer=layer,
                dataset=dataset,
                family=geometry_family(geometry_type),
                paint=paint,
            )
            updated += 1
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geopackage", type=Path)
    args = parser.parse_args()
    count = restyle(args.geopackage.expanduser().resolve())
    print(f"Updated styles for {count} spatial layers")


if __name__ == "__main__":
    main()
