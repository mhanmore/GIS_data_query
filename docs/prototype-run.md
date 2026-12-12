# Standalone planning prototype run

## Purpose

`prototypes/site_briefing.py` translates the three proven QGIS-console scripts into one ordinary Python 3.12 command. It is intentionally a review prototype, not the production adapter architecture.

The run performs exactly this sequence:

1. query Planning Data `title-boundary` with the supplied WGS84 point;
2. retain all containing title candidates and select the smallest containing polygon, unless `--title-reference` selects another candidate;
3. query PlanIt with that polygon;
4. query every dataset advertised by Planning Data using the title polygon's bounding box; and
5. write the results, audit rows, source style evidence and prototype QGIS styles to one GeoPackage.

PlanIt points remain points. The bounding box is used only for the full Planning Data sweep; the selected title polygon is preserved separately as `site_boundary`.

## Environment

The prototype has no `qgis` or `osgeo` Python dependency. GeoPackage I/O and spatial operations use wheel-provided GeoPandas, Pyogrio, Shapely and PyProj builds. QGIS is only used afterwards to inspect the output.

Create the dedicated central environment and project link:

```bash
/opt/homebrew/opt/python@3.12/libexec/bin/python -m venv ~/venvs/py312-gis-data-query
~/venvs/py312-gis-data-query/bin/python -m pip install uv
ln -s ~/venvs/py312-gis-data-query .venv
.venv/bin/uv sync --active --group dev
```

`pyproject.toml` owns direct dependency versions and `uv.lock` owns the complete resolution. Do not install PyQGIS, Homebrew GDAL Python bindings or packages from the QGIS application into this environment.

Run local tests:

```bash
.venv/bin/pytest
```

## Prototype command

```bash
.venv/bin/python prototypes/site_briefing.py \
  --latitude 51.56437 \
  --longitude -0.15386 \
  --output var/work/site-briefing.gpkg
```

The command refuses to replace an existing file unless `--overwrite` is supplied. Use `--title-reference` when several containing title polygons are returned and the smallest polygon is not the intended site. `--start-date YYYY-MM-DD` limits PlanIt history if required.

The full Planning Data sweep can be slow and intentionally continues when an individual dataset fails. Inspect `gdq_search_audit` for empty, failed or truncated datasets rather than treating a completed command as proof of complete coverage.

## Styling review

Each spatial table receives named styles in the GeoPackage `layer_styles` table:

- `source__planning_data__<dataset>` is a non-default translation of raw Planning Data `paint-options` plus documented platform defaults; and
- `briefing__prototype__v1` is the default, editable review style.

Raw style values, provenance, hashes and the proposed treatment are also recorded in `gdq_style_catalogue` and the GeoPackage metadata extension. PlanIt supplies no source style, so only its clearly labelled application style is created.

Polygon styles order features by `_area_m2` descending, so larger polygons are painted first underneath smaller polygons. Prototype fills remain transparent, and authority-scale datasets are boundary-only. Designation layers that need hatching or stippling are explicitly marked `pattern choice intentionally pending prototype review`; this run is intended to expose those gaps before the custom composite style is fixed.

Contextual polygon styles also use the QGIS rule `contains(@map_extent, transform($geometry, @layer_crs, @map_crs))`. A polygon is therefore hidden while it is larger than or clipped by the current canvas and appears once the canvas fully contains it. This is feature-aware and CRS-aware; it avoids guessing one fixed scale for borough-, region- and site-sized polygons. The selected site boundary, title candidates and point layers remain visible independently of this rule.

After changing only style logic, refresh an existing result without repeating any network queries:

```bash
.venv/bin/python prototypes/restyle_geopackage.py var/work/site-briefing.gpkg
```

Open the GeoPackage in the pinned final QGIS application, switch between its named styles, and record decisions for pattern, opacity, line weight, scale visibility and cross-layer order. A GeoPackage stores per-layer feature order and styles, but not a complete QGIS project layer stack; cross-layer ordering will be fixed when the reviewed custom layer is promoted into a QGZ/project template.

For a command-line readability check against the installed final QGIS bundle, scope its PROJ database explicitly:

```bash
PROJ_DATA=/Applications/QGIS-final-4_4_0.app/Contents/Resources/qgis/proj \
  /Applications/QGIS-final-4_4_0.app/Contents/MacOS/ogrinfo \
  -so var/work/site-briefing.gpkg site_boundary
```

Do not export `PROJ_DATA` globally; the project venv and the QGIS application carry different native GIS library builds.
