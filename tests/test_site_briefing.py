import sqlite3

import geopandas as gpd
from shapely.geometry import Point, mapping, box
from prototypes import site_briefing as MODULE


def feature(reference: str, bounds: tuple[float, float, float, float]) -> dict:
    return {
        "type": "Feature",
        "geometry": mapping(box(*bounds)),
        "properties": {"reference": reference},
    }


def test_choose_containing_title_prefers_smallest_polygon() -> None:
    large = feature("large", (-1, -1, 1, 1))
    small = feature("small", (-0.1, -0.1, 0.1, 0.1))
    candidates, selected = MODULE.choose_containing_title(
        [large, small], Point(0, 0)
    )
    assert len(candidates) == 2
    assert selected["properties"]["reference"] == "small"


def test_safe_layer_names_are_stable_and_bounded() -> None:
    value = "Planning Dataset/" + "x" * 100
    assert MODULE.safe_layer_name(value) == MODULE.safe_layer_name(value)
    assert len(MODULE.safe_layer_name(value)) <= 62


def test_polygon_qml_has_descending_area_order() -> None:
    qml = MODULE.qml_style("polygon", "#003078", 0.16)
    assert 'asc="0"' in qml
    assert "_area_m2" in qml


def test_polygon_qml_can_require_canvas_to_contain_feature() -> None:
    expression = "contains(@map_extent, transform($geometry, @layer_crs, @map_crs))"
    qml = MODULE.qml_style(
        "polygon", "#003078", 0.16, visibility_expression=expression
    )
    assert 'type="RuleRenderer"' in qml
    assert expression in qml
    assert "Visible when canvas contains feature" in qml


def test_geopackage_keeps_named_styles_and_metadata(tmp_path) -> None:
    path = tmp_path / "style-smoke.gpkg"
    frame = gpd.GeoDataFrame(
        [{"reference": "test", "_area_m2": 1.0}],
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    MODULE.write_layer(path, "test_polygons", frame)
    with sqlite3.connect(path) as connection:
        MODULE.initialise_metadata(connection)
        MODULE.add_layer_styles(
            connection,
            layer="test_polygons",
            dataset="conservation-area",
            family="polygon",
            paint={"colour": "#78AA00"},
        )
    with sqlite3.connect(path) as connection:
        geometry_column = connection.execute(
            "SELECT column_name FROM gpkg_geometry_columns WHERE table_name='test_polygons'"
        ).fetchone()[0]
        styles = connection.execute(
            """SELECT styleName, f_geometry_column, useAsDefault
               FROM layer_styles WHERE f_table_name='test_polygons'
               ORDER BY styleName"""
        ).fetchall()
        metadata_count = connection.execute(
            """SELECT count(*) FROM gpkg_metadata_reference
               WHERE table_name='test_polygons'"""
        ).fetchone()[0]
    assert styles == [
        ("briefing__prototype__v1", geometry_column, 1),
        ("source__planning_data__conservation-area", geometry_column, 0),
    ]
    assert metadata_count == 2
