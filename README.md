# GIS Data Query

Local-first personal planning intelligence and site investigation platform for Apple Silicon macOS. Resolve a coordinate or site boundary, query public spatial sources, and produce an interactive MapLibre briefing, PDF and optional styled GeoPackage/QGIS project. Target five minutes per ordinary site, subject to source availability.

The Python/GDAL core is independent of QGIS; headless PyQGIS is an optional export worker. Deploy via native ARM64 Docker Compose, with local storage and no mandatory VPS or QGIS Server.

- [Architecture and implementation backlog](TODO.md)
- [Source registry](catalogue/README.md)
- [Planning application API research](planning-applications-research.md)
- Existing console prototypes in `prototypes/` are reference implementations for adapter extraction.

Design stage: container deployment and end-to-end report generation are not yet implemented or benchmarked.
