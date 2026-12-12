# Local macOS execution environment

## Decision

Develop and run GIS Data Query natively on Apple Silicon macOS. Use a dedicated locked Python environment for the application, the Homebrew Cask QGIS application as a separate runtime, and the existing Docker Desktop PostgreSQL service only as optional database infrastructure.

Docker application containers, UTM and headless PyQGIS remain possible portability or fallback paths. They are not the primary development or execution environment.

## Runtime boundaries

| Runtime | Responsibility | Must not provide |
|---|---|---|
| Project Python 3.12 environment | FastAPI, source adapters, canonical models, spatial analysis, report generation and database client | PyQGIS or packages imported from the QGIS bundle |
| Native Playwright/Chromium | MapLibre rendering and PDF production | Core spatial processing |
| Homebrew Cask QGIS | Interactive investigation, generated GeoPackage/QGZ verification and explicit `qgis_process` jobs | The core application's Python interpreter |
| Docker Desktop PostgreSQL | Optional project database and PostGIS when justified | A mandatory dependency for ordinary file-based reports |
| Homebrew GIS tools | Operator-invoked tools such as `gdalinfo` and `ogr2ogr` | Uncontrolled libraries injected into the project Python process |

Keeping these boundaries explicit avoids mixing QGIS, Homebrew and Python-wheel builds of GDAL, PROJ and GEOS in one interpreter.

## Python environment and dependency control

Use the existing central-environment convention:

```text
~/venvs/py312-gis-data-query
~/GIS/GIS_data_query/.venv -> ~/venvs/py312-gis-data-query
```

The shared `~/venvs/py312-geo` environment belongs to general GIS work and another project. Do not install this application's dependencies into it.

The repository will own:

- `pyproject.toml` for direct runtime and development dependencies;
- `uv.lock` for exact Python dependency resolution;
- `.python-version` for the supported Python 3.12 line; and
- the `.venv` symlink for editor and command discovery.

The first locked environment supports the standalone `prototypes/site_briefing.py` review run with Requests, GeoPandas, Pyogrio, Shapely and PyProj. It deliberately excludes PyQGIS and direct `osgeo` bindings; see `prototype-run.md` for setup and execution.

Run application, test and tooling commands through the locked environment. Do not treat an ad hoc `pip freeze` as the dependency specification. Update dependencies deliberately, review the lockfile diff and rerun spatial smoke tests.

Start with Shapely, PyProj and Pyogrio rather than direct `osgeo` bindings. Binary geospatial wheels may embed different native library versions, so diagnostics must report at least:

- Python version and machine architecture;
- Pyogrio and its GDAL version;
- PyProj and its PROJ version;
- Shapely and its GEOS version; and
- Rasterio and its GDAL version if raster support is enabled.

Do not set `GDAL_DATA`, `PROJ_DATA`, `PYTHONPATH`, `DYLD_LIBRARY_PATH` or QGIS paths globally. Any required variables belong in a narrowly scoped command wrapper.

## Native QGIS

QGIS is installed as a Homebrew Cask application and carries its own Python and compiled geospatial libraries. Treat it as an external application.

Configuration must select the final QGIS application bundle explicitly. A development/nightly QGIS installation may coexist on the Mac and must never be selected by an ambiguous `PATH` lookup. Put the selected application path in ignored local configuration, with a documented example value such as:

```text
QGIS_APP_PATH=/Applications/QGIS-final-4_4_0.app
```

The repository should provide a wrapper for `qgis_process` that derives resource paths from `QGIS_APP_PATH` and scopes them to the child process. Validate CRS lookup, EPSG database access, Processing availability, GeoPackage opening and QGZ reopen. Do not import `qgis` from the project venv.

The QGIS version is an integration dependency. Record it in report diagnostics and acceptance results, but upgrade it independently from the core Python lock.

## PostgreSQL and PostGIS

An existing PostgreSQL service runs in Docker Desktop. The first implementation remains file-based and must work without the database.

If database-backed caching or job state becomes useful:

1. inspect and record the running PostgreSQL image and major version;
2. confirm whether PostGIS is installed and test `CREATE EXTENSION postgis` in a disposable project database;
3. create a dedicated database and least-privilege role for this application;
4. keep credentials outside Git;
5. add versioned schema migrations; and
6. document backup and restore before storing unique state.

Do not share application tables with unrelated databases merely because the server already exists. GeoPackage and immutable report directories remain the interchange and report-output formats.

## Native browser and PDF rendering

Install and pin Playwright in a separate dependency group, but run it on macOS. The native browser can use the Mac graphics stack for MapLibre rendering. Keep the renderer behind a job interface so a container or remote worker can replace it later without changing the report model.

Acceptance must use actual generated maps and verify fonts, tiles, attribution, hyperlinks, page breaks, blend behavior and target print resolution. Browser startup alone is not sufficient.

## Local storage

Keep generated state under ignored directories such as:

```text
var/cache/
var/work/
var/reports/
```

Write each report in scratch space on the destination filesystem, then publish it with an atomic rename. Never share a writable GeoPackage between concurrent jobs. A refresh creates a new immutable snapshot rather than modifying a previous report or manual QGIS analysis.

## Initial environment acceptance

The environment spike is complete when it can reproducibly:

1. create/synchronise the dedicated environment from repository metadata;
2. start the API on `127.0.0.1:8080`;
3. transform a test geometry between EPSG:4326 and EPSG:27700;
4. write and reopen a GeoPackage containing geometry and licensing metadata;
5. render a deterministic MapLibre page and PDF with native Playwright;
6. open the GeoPackage and a generated relative-path QGZ in the selected final QGIS application;
7. run `qgis_process` through the scoped wrapper without CRS database errors; and
8. emit a diagnostic manifest containing the runtime and native-library versions.

PostgreSQL/PostGIS is a separate optional acceptance track and must not block this milestone.
