#!/usr/bin/env python3
"""Standalone prototype: coordinate to styled planning GeoPackage.

This translates the three proven QGIS-console algorithms into an ordinary
Python 3.12 process. It deliberately has no PyQGIS dependency.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable
from xml.sax.saxutils import escape

import geopandas as gpd
import pyogrio
import requests
from pyproj import Transformer
from requests.adapters import HTTPAdapter
from shapely.geometry import Point, box, mapping, shape
from shapely.ops import transform
from urllib3.util.retry import Retry


PLANNING_DATA = "https://www.planning.data.gov.uk"
PLANIT = "https://www.planit.org.uk/api/applics/geojson"
PAGE_SIZE = 100
USER_AGENT = "GIS-Data-Query-Prototype/0.1"
AREA_TRANSFORMER = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


@dataclass(frozen=True)
class SearchResult:
    features: list[dict[str, Any]]
    truncated: bool = False


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        status=3,
        backoff_factor=0.75,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def metric_area(geometry: Any) -> float:
    return float(transform(AREA_TRANSFORMER.transform, geometry).area)


def safe_layer_name(value: str, suffix: str = "") -> str:
    raw = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "layer"
    raw = f"{raw}{suffix}"
    if len(raw) <= 62:
        return raw
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    return f"{raw[:53]}_{digest}"


def catalogue_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        rows = payload.get("datasets", payload.get("dataset", []))
        return rows if isinstance(rows, list) else []
    return []


def paged_planning_features(
    session: requests.Session,
    *,
    dataset: str,
    geometry_wkt: str,
    max_results: int,
) -> SearchResult:
    features: list[dict[str, Any]] = []
    offset = 0
    capped = False
    while offset < max_results:
        response = session.get(
            f"{PLANNING_DATA}/entity.geojson",
            params={
                "geometry": geometry_wkt,
                "geometry_relation": "intersects",
                "dataset": dataset,
                "limit": PAGE_SIZE,
                "offset": offset,
            },
            timeout=90,
        )
        response.raise_for_status()
        payload = response.json()
        batch = payload.get("features", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"{dataset}: response features is not a list")
        features.extend(batch)
        offset += len(batch)
        capped = capped or bool(payload.get("count_is_capped"))
        if len(batch) < PAGE_SIZE:
            break
    return SearchResult(features, capped or offset >= max_results)


def choose_containing_title(
    features: Iterable[dict[str, Any]], point: Point, reference: str | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    candidates: list[tuple[float, dict[str, Any]]] = []
    for feature in features:
        geometry_value = feature.get("geometry")
        if not geometry_value:
            continue
        geometry = shape(geometry_value)
        if not geometry.covers(point):
            continue
        properties = feature.get("properties", {})
        if reference is not None and str(properties.get("reference")) != reference:
            continue
        candidates.append((metric_area(geometry), feature))
    if not candidates:
        qualifier = f" with reference {reference!r}" if reference else ""
        raise RuntimeError(f"No title boundary contains the supplied point{qualifier}")
    candidates.sort(key=lambda pair: pair[0])
    return [feature for _, feature in candidates], candidates[0][1]


def query_planit(
    session: requests.Session, boundary: Any, start_date: str | None = None
) -> SearchResult:
    params: dict[str, Any] = {
        "boundary": json.dumps(mapping(boundary), separators=(",", ":")),
        "pg_sz": PAGE_SIZE,
        "compress": "on",
        "sort": "name",
    }
    if start_date:
        params["start_date"] = start_date
    features: list[dict[str, Any]] = []
    page = 1
    while True:
        params["page"] = page
        response = session.get(PLANIT, params=params, timeout=90)
        response.raise_for_status()
        payload = response.json()
        if payload.get("error"):
            raise RuntimeError(str(payload["error"]))
        batch = payload.get("features", [])
        if not isinstance(batch, list):
            raise RuntimeError("PlanIt response features is not a list")
        features.extend(batch)
        total = payload.get("total")
        if not batch or (total is not None and len(features) >= int(total)):
            break
        if total is None and len(batch) < PAGE_SIZE:
            break
        page += 1
        time.sleep(1)
    points = [
        feature
        for feature in features
        if feature.get("geometry", {}).get("type") == "Point"
    ]
    return SearchResult(points)


def normalise_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return value


def features_frame(features: Iterable[dict[str, Any]]) -> gpd.GeoDataFrame:
    records: list[dict[str, Any]] = []
    geometries: list[Any] = []
    for feature in features:
        geometry_value = feature.get("geometry")
        if not geometry_value:
            continue
        properties = {
            str(key): normalise_value(value)
            for key, value in feature.get("properties", {}).items()
            if key != "geometry"
        }
        geometry = shape(geometry_value)
        properties["_area_m2"] = metric_area(geometry) if geometry.geom_type.endswith("Polygon") else None
        records.append(properties)
        geometries.append(geometry)
    return gpd.GeoDataFrame(records, geometry=geometries, crs="EPSG:4326")


def geometry_family(geometry: Any) -> str:
    name = geometry.geom_type
    if name.endswith("Polygon"):
        return "polygon"
    if name.endswith("LineString"):
        return "line"
    if name.endswith("Point"):
        return "point"
    return "other"


def split_by_family(features: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for feature in features:
        geometry_value = feature.get("geometry")
        if not geometry_value:
            continue
        result.setdefault(geometry_family(shape(geometry_value)), []).append(feature)
    return result


def write_layer(path: Path, layer: str, frame: gpd.GeoDataFrame) -> None:
    if frame.empty:
        return
    pyogrio.write_dataframe(frame, path, layer=layer, driver="GPKG", append=False)


def parse_paint_options(entry: dict[str, Any]) -> dict[str, Any]:
    raw = entry.get("paint-options")
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def rgba(colour: str, opacity: float) -> str:
    colour = colour.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", colour):
        colour = "003078"
    red, green, blue = (int(colour[index:index + 2], 16) for index in (0, 2, 4))
    alpha = max(0, min(255, round(opacity * 255)))
    return f"{red},{green},{blue},{alpha}"


def qml_style(
    family: str,
    colour: str,
    opacity: float,
    boundary_only: bool = False,
    outline_width: float = 0.4,
    visibility_expression: str | None = None,
) -> str:
    fill = rgba(colour, 0 if boundary_only else opacity)
    outline = rgba(colour, 1)
    if family == "point":
        symbol_type, layer_class = "marker", "SimpleMarker"
        options = {
            "name": "circle", "color": fill, "outline_color": outline,
            "outline_width": "0.2", "size": "2.5",
        }
    elif family == "line":
        symbol_type, layer_class = "line", "SimpleLine"
        options = {"line_color": outline, "line_width": "0.6", "line_style": "solid"}
    else:
        symbol_type, layer_class = "fill", "SimpleFill"
        options = {
            "color": fill, "outline_color": outline, "outline_style": "solid",
            "outline_width": str(outline_width), "joinstyle": "miter",
        }
    option_xml = "".join(
        f'<Option name="{escape(key)}" type="QString" value="{escape(value)}"/>'
        for key, value in options.items()
    )
    orderby = ""
    enable_order = "0"
    if family == "polygon":
        enable_order = "1"
        orderby = (
            '<orderby enabled="1"><orderByClause asc="0" nullsFirst="0">'
            '<expression>&quot;_area_m2&quot;</expression></orderByClause></orderby>'
        )
    symbol_xml = (
        f'<symbols><symbol name="0" type="{symbol_type}" alpha="1" clip_to_extent="1">'
        f'<layer class="{layer_class}" enabled="1" pass="0"><Option type="Map">'
        f'{option_xml}</Option></layer></symbol></symbols>'
    )
    if visibility_expression:
        renderer = (
            f'<renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="{enable_order}">'
            '<rules key="{34161c74-a955-41fb-ac81-395897db3399}">'
            f'<rule filter="{escape(visibility_expression)}" '
            'label="Visible when canvas contains feature" '
            'key="{b2a2c1d2-d7a9-49e4-bf04-0d13c214bfb1}" symbol="0"/>'
            f'</rules>{symbol_xml}{orderby}</renderer-v2>'
        )
    else:
        renderer = (
            f'<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="{enable_order}">'
            f'{symbol_xml}{orderby}</renderer-v2>'
        )
    return (
        '<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">'
        '<qgis version="3.40.0" styleCategories="Symbology">'
        f'{renderer}</qgis>'
    )


def initialise_metadata(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS layer_styles (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          f_table_catalog TEXT, f_table_schema TEXT, f_table_name TEXT NOT NULL,
          f_geometry_column TEXT, styleName TEXT NOT NULL, styleQML TEXT,
          styleSLD TEXT, useAsDefault INTEGER NOT NULL DEFAULT 0,
          description TEXT, owner TEXT, ui TEXT, update_time DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS gdq_run (
          key TEXT PRIMARY KEY, value TEXT
        );
        CREATE TABLE IF NOT EXISTS gdq_search_audit (
          dataset TEXT, layer_name TEXT, feature_count INTEGER,
          status TEXT, detail TEXT, retrieved_at TEXT
        );
        CREATE TABLE IF NOT EXISTS gdq_style_catalogue (
          layer_name TEXT, style_name TEXT, provenance TEXT,
          is_default INTEGER, raw_style_json TEXT, treatment TEXT,
          qml_sha256 TEXT, created_at TEXT,
          PRIMARY KEY (layer_name, style_name)
        );
        CREATE TABLE IF NOT EXISTS gpkg_metadata (
          id INTEGER PRIMARY KEY AUTOINCREMENT, md_scope TEXT NOT NULL DEFAULT 'dataset',
          md_standard_uri TEXT NOT NULL, mime_type TEXT NOT NULL DEFAULT 'text/xml',
          metadata TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gpkg_metadata_reference (
          reference_scope TEXT NOT NULL, table_name TEXT, column_name TEXT,
          row_id_value INTEGER, timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
          md_file_id INTEGER NOT NULL, md_parent_id INTEGER,
          FOREIGN KEY (md_file_id) REFERENCES gpkg_metadata(id),
          FOREIGN KEY (md_parent_id) REFERENCES gpkg_metadata(id)
        );
        """
    )
    for table in ("gpkg_metadata", "gpkg_metadata_reference"):
        connection.execute(
            """INSERT OR IGNORE INTO gpkg_extensions
               (table_name, column_name, extension_name, definition, scope)
               VALUES (?, NULL, 'gpkg_metadata',
               'http://www.geopackage.org/spec/#extension_metadata', 'read-write')""",
            (table,),
        )


def store_style(
    connection: sqlite3.Connection,
    *,
    layer: str,
    style_name: str,
    qml: str,
    provenance: str,
    default: bool,
    raw: dict[str, Any] | None,
    treatment: str,
) -> None:
    geometry_row = connection.execute(
        "SELECT column_name FROM gpkg_geometry_columns WHERE table_name = ?", (layer,)
    ).fetchone()
    geometry_column = geometry_row[0] if geometry_row else "geom"
    connection.execute(
        "DELETE FROM layer_styles WHERE f_table_name = ? AND styleName = ?",
        (layer, style_name),
    )
    connection.execute(
        """INSERT OR REPLACE INTO layer_styles
           (f_table_catalog, f_table_schema, f_table_name, f_geometry_column,
            styleName, styleQML, styleSLD, useAsDefault, description, owner, ui)
           VALUES ('', '', ?, ?, ?, ?, '', ?, ?, 'GIS Data Query', '')""",
        (layer, geometry_column, style_name, qml, int(default), treatment),
    )
    connection.execute(
        """UPDATE layer_styles SET update_time = ?
           WHERE f_table_name = ? AND styleName = ?""",
        (utc_now(), layer, style_name),
    )
    connection.execute(
        """INSERT OR REPLACE INTO gdq_style_catalogue
           (layer_name, style_name, provenance, is_default, raw_style_json,
            treatment, qml_sha256, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            layer, style_name, provenance, int(default),
            json.dumps(raw, sort_keys=True) if raw is not None else None,
            treatment, hashlib.sha256(qml.encode("utf-8")).hexdigest(), utc_now(),
        ),
    )
    metadata = json.dumps(
        {"style_name": style_name, "provenance": provenance, "raw": raw,
         "treatment": treatment, "qml_sha256": hashlib.sha256(qml.encode()).hexdigest()},
        sort_keys=True,
    )
    existing_metadata = connection.execute(
        """SELECT reference.md_file_id, metadata.metadata
           FROM gpkg_metadata_reference AS reference
           JOIN gpkg_metadata AS metadata ON metadata.id = reference.md_file_id
           WHERE reference.reference_scope = 'table' AND reference.table_name = ?""",
        (layer,),
    ).fetchall()
    for metadata_id, metadata_json in existing_metadata:
        try:
            same_style = json.loads(metadata_json).get("style_name") == style_name
        except (json.JSONDecodeError, AttributeError):
            same_style = False
        if not same_style:
            continue
        connection.execute(
            "DELETE FROM gpkg_metadata_reference WHERE table_name = ? AND md_file_id = ?",
            (layer, metadata_id),
        )
        connection.execute(
            """DELETE FROM gpkg_metadata WHERE id = ? AND NOT EXISTS
               (SELECT 1 FROM gpkg_metadata_reference WHERE md_file_id = ?)""",
            (metadata_id, metadata_id),
        )
    standard_uri = (
        "https://github.com/digital-land/specification/blob/main/content/field/paint-options.md"
        if provenance == "source_platform"
        else "https://github.com/mh/GIS-Data-Query/blob/main/docs/source-style-discovery.md"
    )
    cursor = connection.execute(
        """INSERT INTO gpkg_metadata (md_scope, md_standard_uri, mime_type, metadata)
           VALUES ('featureType', ?, 'application/json', ?)""",
        (standard_uri, metadata),
    )
    connection.execute(
        """INSERT INTO gpkg_metadata_reference
           (reference_scope, table_name, md_file_id) VALUES ('table', ?, ?)""",
        (layer, cursor.lastrowid),
    )


def custom_treatment(
    layer: str, dataset: str, family: str, source_colour: str
) -> tuple[str, bool, float, str, float]:
    if layer == "site_boundary":
        return "selected site: dominant red outline and light transparent fill", False, 0.08, "#d4351c", 0.9
    if layer == "title_candidates":
        return "unselected title candidates: subdued outline and light transparent fill", False, 0.05, "#505a5f", 0.3
    if family == "point":
        return "point marker", False, 0.86, source_colour, 0.4
    if family == "line":
        return "line symbol", False, 1.0, source_colour, 0.6
    boundary_only = dataset in {"local-planning-authority", "local-authority-district"}
    pattern_gap = family == "polygon" and any(
        token in dataset
        for token in ("conservation-area", "tree-preservation", "special-scientific", "tree")
    )
    treatment = "boundary-only" if boundary_only else "transparent fill"
    if pattern_gap:
        treatment += "; pattern choice intentionally pending prototype review"
    return treatment, boundary_only, 0.16, source_colour, 0.4


def add_layer_styles(
    connection: sqlite3.Connection,
    *,
    layer: str,
    dataset: str,
    family: str,
    paint: dict[str, Any] | None,
) -> None:
    source = paint or {}
    source_colour = str(source.get("colour", "#003078"))
    try:
        source_opacity = float(source.get("opacity", 0.6))
    except (TypeError, ValueError):
        source_opacity = 0.6
    source_qml = qml_style(family, source_colour, source_opacity)
    store_style(
        connection, layer=layer, style_name=f"source__planning_data__{dataset}",
        qml=source_qml, provenance="source_platform", default=False,
        raw=paint, treatment="Planning Data paint-options plus documented platform defaults",
    )
    treatment, boundary_only, opacity, custom_colour, outline_width = custom_treatment(
        layer, dataset, family, source_colour
    )
    custom_qml = qml_style(
        family,
        custom_colour,
        opacity,
        boundary_only,
        outline_width,
        (
            "contains(@map_extent, transform($geometry, @layer_crs, @map_crs))"
            if family == "polygon" and layer not in {"site_boundary", "title_candidates"}
            else None
        ),
    )
    if family == "polygon" and layer not in {"site_boundary", "title_candidates"}:
        treatment += "; visible only when canvas fully contains feature"
    store_style(
        connection, layer=layer, style_name="briefing__prototype__v1",
        qml=custom_qml, provenance="application_composite", default=True,
        raw=None, treatment=treatment,
    )


def add_planit_style(connection: sqlite3.Connection, layer: str) -> None:
    qml = qml_style("point", "#236edc", 0.86)
    store_style(
        connection, layer=layer, style_name="briefing__planit__v1", qml=qml,
        provenance="application_composite", default=True, raw=None,
        treatment="PlanIt supplies no style; prototype blue point marker",
    )


def audit(
    connection: sqlite3.Connection,
    dataset: str,
    layer: str | None,
    count: int,
    status: str,
    detail: str = "",
) -> None:
    connection.execute(
        """INSERT INTO gdq_search_audit
           (dataset, layer_name, feature_count, status, detail, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (dataset, layer, count, status, detail, utc_now()),
    )


def run(args: argparse.Namespace) -> Path:
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not args.overwrite:
        raise FileExistsError(f"Output exists: {output}; pass --overwrite to replace it")
    if output.exists():
        output.unlink()

    point = Point(args.longitude, args.latitude)
    session = build_session()

    title_result = paged_planning_features(
        session, dataset="title-boundary", geometry_wkt=point.wkt,
        max_results=args.max_results_per_dataset,
    )
    candidates, selected_feature = choose_containing_title(
        title_result.features, point, args.title_reference
    )
    selected_geometry = shape(selected_feature["geometry"])

    title_frame = features_frame(candidates)
    selected_reference = str(selected_feature.get("properties", {}).get("reference", ""))
    if "reference" not in title_frame.columns:
        raise RuntimeError("Title boundary response has no reference field")
    title_frame["_selected"] = title_frame["reference"].astype(str) == selected_reference
    write_layer(output, "title_candidates", title_frame)
    selected_frame = features_frame([selected_feature])
    write_layer(output, "site_boundary", selected_frame)

    planit_result = query_planit(session, selected_geometry, args.start_date)
    if planit_result.features:
        write_layer(output, "planit_applications", features_frame(planit_result.features))

    catalogue_response = session.get(f"{PLANNING_DATA}/dataset.json", timeout=90)
    catalogue_response.raise_for_status()
    catalogue = catalogue_rows(catalogue_response.json())
    bbox_wkt = box(*selected_geometry.bounds).wkt

    with sqlite3.connect(output) as connection:
        initialise_metadata(connection)
        run_values = {
            "created_at": utc_now(), "latitude": str(args.latitude),
            "longitude": str(args.longitude), "selected_title_reference": selected_reference,
            "planning_query_geometry": "selected title boundary bounding box",
        }
        connection.executemany(
            "INSERT OR REPLACE INTO gdq_run (key, value) VALUES (?, ?)", run_values.items()
        )
        add_layer_styles(
            connection, layer="title_candidates", dataset="title-boundary",
            family="polygon", paint={},
        )
        add_layer_styles(
            connection, layer="site_boundary", dataset="title-boundary",
            family="polygon", paint={},
        )
        audit(connection, "title-boundary", "site_boundary", len(candidates), "loaded")
        if planit_result.features:
            add_planit_style(connection, "planit_applications")
        audit(
            connection, "planit.planning-application",
            "planit_applications" if planit_result.features else None,
            len(planit_result.features), "loaded" if planit_result.features else "empty",
        )

    for index, entry in enumerate(catalogue, start=1):
        dataset = entry.get("dataset")
        if not dataset:
            continue
        print(f"[{index}/{len(catalogue)}] {dataset}", flush=True)
        try:
            result = paged_planning_features(
                session, dataset=dataset, geometry_wkt=bbox_wkt,
                max_results=args.max_results_per_dataset,
            )
            families = split_by_family(result.features)
            written: list[tuple[str, str, int]] = []
            for family, features in families.items():
                if family == "other":
                    continue
                layer = safe_layer_name(f"planning_{dataset}", f"_{family}")
                write_layer(output, layer, features_frame(features))
                written.append((layer, family, len(features)))
            with sqlite3.connect(output) as connection:
                initialise_metadata(connection)
                paint = parse_paint_options(entry)
                for layer, family, count in written:
                    add_layer_styles(
                        connection, layer=layer, dataset=dataset,
                        family=family, paint=paint,
                    )
                    audit(
                        connection, dataset, layer, count,
                        "truncated" if result.truncated else "loaded",
                    )
                if not written:
                    audit(connection, dataset, None, 0, "empty")
        except Exception as error:  # preserve other successful dataset results
            with sqlite3.connect(output) as connection:
                initialise_metadata(connection)
                audit(connection, dataset, None, 0, "error", str(error))

    return output


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--latitude", type=float, required=True)
    result.add_argument("--longitude", type=float, required=True)
    result.add_argument("--output", type=Path, required=True)
    result.add_argument("--title-reference", help="Select a specific containing title reference")
    result.add_argument("--start-date", help="Optional PlanIt start date (YYYY-MM-DD)")
    result.add_argument("--max-results-per-dataset", type=int, default=10_000)
    result.add_argument("--overwrite", action="store_true")
    return result


def main() -> None:
    args = parser().parse_args()
    output = run(args)
    print(f"GeoPackage written: {output}")


if __name__ == "__main__":
    main()
