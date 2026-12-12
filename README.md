# GIS Data Query

Local-first personal planning intelligence and site investigation platform for Apple Silicon macOS. Resolve a coordinate or site boundary, query public spatial sources, and produce an interactive MapLibre briefing, PDF and optional styled GeoPackage/QGIS project. Target five minutes per ordinary site, subject to source availability.

The Python/GDAL core runs natively on Apple Silicon in a dedicated, locked Python 3.12 environment. QGIS remains a separate application/runtime, and the existing Docker Desktop PostgreSQL service is optional infrastructure rather than an application host. There is no mandatory VPS, QGIS Server or database.

- [Architecture and implementation backlog](TODO.md)
- [Local macOS execution environment](docs/local-macos-environment.md)
- [Proven endpoint algorithms](docs/proven-endpoint-algorithms.md)
- [Standalone prototype run](docs/prototype-run.md)
- [Source styling discovery and GeoPackage persistence](docs/source-style-discovery.md)
- [Source registry](catalogue/README.md)
- [Planning application API research](planning-applications-research.md)
- Existing console prototypes in `prototypes/` are reference implementations for adapter extraction.

Prototype stage: a standalone coordinate-to-GeoPackage review run is available; the production adapters and end-to-end report generation are not yet implemented or benchmarked.
