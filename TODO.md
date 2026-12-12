# TODO — GIS Data Query

## Vision
Build a QGIS-first, extensible tool that identifies, queries, styles and loads relevant UK public geospatial data for a selected feature or canvas extent. Assemble an auditable site snapshot for planning, land ownership, heritage, environmental, contamination, mining, flooding and historical-land-use research. Work with openly accessible authoritative sources without implying equivalence to insured commercial searches.

## Design principles (decide before implementation)
- [ ] **QGIS-native execution is mandatory.** Develop and test within the QGIS Python environment using PyQGIS, Qt and QGIS network/task facilities; the intended product is a QGIS plugin. Console prototypes are starting points, not standalone Python applications. Avoid dependencies requiring a separate interpreter or incompatible Qt/GDAL installations. Separate reusable query logic from GUI and project mutation; move network work off the GUI thread in the plugin, support cancellation, and perform layer/project updates on the main thread. Test supported QGIS versions and platforms.
- [ ] **Adopt government and geospatial standards first.** Review the [UK Geospatial Data Standards Register](https://www.gov.uk/government/publications/uk-geospatial-data-standards-register/national-geospatial-data-standards-register), UK GEMINI / ISO 19115 metadata, [DCAT 3 government recommendation](https://www.gov.uk/government/publications/recommended-open-standards-for-government/using-metadata-to-describe-data-assets-in-a-data-catalogue), INSPIRE where applicable, the GDS API guidance and the [Planning Data specifications](https://www.planning.data.gov.uk/guidance/specifications/). Document selected versions, mappings and exceptions in an architecture decision record. Be compatible with standards; do not claim official compliance without tests.
- [ ] **Canonical Git-tracked source registry.** Use a human/AI-editable, deterministic flat-file representation (initial proposal: YAML or JSON; evaluate compact NDJSON with one record per source for cleaner diffs). Keep persistent stable IDs; separate *index/catalogue pages* from *actual data services* using a `kind` field or separate flat files with the same schema conventions. Do not scatter endpoint URLs throughout application code.
- [ ] **Schema, provenance and validation.** Add a JSON Schema and tests for identifiers, publisher, title, source/index URL, protocol, service URL, layer/collection ID, geographic coverage, CRS, licence/attribution, discovery method, upstream metadata URL, source revision, last checked, check status, supported queries, geometry, access restrictions, confidence and styling metadata. Preserve raw upstream metadata or a link/hash; map fields to GEMINI/DCAT where meaningful. Allow unknown/null, not invented metadata.
- [ ] **Registry automation under review.** Crawlers/AI may propose new entries and edits, but submit them as auditable pull requests with before/after differences and supporting upstream URLs. Verify endpoint identity, permissions, licensing, schema and coverage before activation. Never silently delete or overwrite a source.
- [ ] **Separate metadata and data.** Source registry is version-controlled; fetched features, large caches and imagery are not committed. Keep stable dataset identities independent of changing service URLs. Store retrieval history, dataset vintage and evidence of failed lookups.
- [ ] **Open formats, interoperability and maintainability.** Favour OGC API Features, WFS, WMS/WMTS, GeoJSON, GeoPackage, GeoTIFF and OpenAPI where available; support ArcGIS REST and XYZ as pragmatic adapters. Use BNG EPSG:27700 for UK analysis where appropriate and retain declared source CRS. Avoid provider lock-in and undocumented scraping.

## Phase 1 — catalogue and discovery
- [ ] Catalogue schema and sample entries; define dataset-vs-service-vs-collection identities and relationships; distinguish authoritative, third-party and derived sources.
- [ ] Seed **discovery index URLs** in the registry: [data.gov.uk](https://www.data.gov.uk/), [data.gov.uk API catalogue](https://www.api.gov.uk/gds/data-gov-uk/), [planning.data.gov.uk](https://www.planning.data.gov.uk/), [Planning Data specifications](https://www.planning.data.gov.uk/guidance/specifications/), [Defra Data Services](https://environment.data.gov.uk/), [Defra Open Data](https://environment.data.gov.uk/dataset/), [Natural England open data](https://naturalengland-defra.opendata.arcgis.com/), [BGS](https://www.bgs.ac.uk/technologies/web-services/api/), [Historic England](https://historicengland.org.uk/listing/the-list/data-downloads/), [Mining Remediation Authority](https://www.miningremediation.gov.uk/), [OS OpenData](https://www.ordnancesurvey.co.uk/products/open-data), [NLS historical maps](https://geo.nls.uk/maps/api/nls/), local authority open-data/ArcGIS portals, [UK Geospatial Data Standards Register](https://www.gov.uk/government/publications/uk-geospatial-data-standards-register/national-geospatial-data-standards-register) and [GDS standards catalogue](https://www.gov.uk/government/publications/data-standards-authority-standards-catalogue/standards-catalogue). Treat initial entries as discovery candidates, not verified GIS endpoints.
- [ ] Enumerate catalogue resources using DCAT, CKAN and searchable APIs where possible; use web pages / feeds / sitemaps only when necessary. Detect additions, changes, deprecations, service URL migrations and new versions.
- [ ] Protocol adapters: planning.data.gov.uk collections, ArcGIS REST FeatureServer/MapServer, OGC API Features, WFS, WMS/WMTS, XYZ/TileJSON, file downloads, and optional STAC imagery.
- [ ] Discover metadata and service capabilities, pagination, bounding-box filters, geometry field, available formats, scale limits, layer counts, dates and licensing. Implement rate limiting, retries, caching, bounded requests and per-provider concurrency controls.
- [ ] Query QGIS canvas, selected feature or drawn AOI; user-selectable/per-dataset buffer. Detect genuine spatial overlap and skip empty datasets. De-duplicate repeated runs and refresh for new extents.
- [ ] First coverage: planning boundaries/designations, environment and pollution/landfill, flood and groundwater, ecology, heritage, geology/mining, ownership identifiers and historic imagery. Add related data only when evidence of lawful public access exists.

## Phase 2 — styling and presentation
- [ ] Automatically discover publisher style from ArcGIS `drawingInfo`, WMS named styles and `GetLegendGraphic`, SLD, QML, accompanying layer files or style guidance. Test QGIS's native ArcGIS renderer translation.
- [ ] Store **publisher** and **composite** styles separately; publisher fidelity where possible, and accessible overlay styling with patterns/line types as well as colours. Record style provenance, licence and version.
- [ ] Import field aliases, coded domains, display labels, scale ranges, metadata links and required attributions. Group layers into stable thematic trees with consistent naming.
- [ ] Load vector features as temporary QGIS layers initially (offer save to GeoPackage or PostGIS); use remote raster layers for historical imagery/maps where allowed.

## Phase 3 — history and evidence
- [ ] Esri World Imagery Wayback: discover release history; identify locally distinct releases across AOI; distinguish publication from image acquisition dates; query attribution and usage terms.
- [ ] Historical OS mapping (e.g. NLS) and other imagery time series; maintain survey/acquisition date vs publication date distinctions.
- [ ] Exploratory AI-assisted classification of former industrial features from georeferenced maps, keeping source references, confidence and manual-review status.
- [ ] Site search audit with success/zero-results/error/not-checked distinctions, time, parameters, dataset version, evidence URL, licence and limitations; export a reproducible snapshot/report.
- [ ] Compare coverage against commercial environmental-search inventories to identify openly reusable evidence versus proprietary modelling, interpretation and insured conclusions.

## Phase 4 — integration, tests and maintenance
- [ ] Implement a QGIS plugin; evaluate a complementary Processing provider; keep discovery logic independently testable. Assess PostGIS cache and QGIS Server reuse.
- [ ] CI: schema validation, duplicate ID checks, source URL/HTTP health, capabilities parsing fixtures, QGIS-compatible style tests, licensing flags and change report generation.
- [ ] Scheduled registry maintenance workflow: monitor index websites, API metadata, RSS/sitemaps/releases; propose PRs for changed/new entries, never auto-merge unreviewed AI changes.
- [ ] Test against small/large sites, multiple CRS, no-data responses, unavailable services, non-overlapping polygons, thousands of features, timeouts and mixed licence conditions.
- [ ] Documentation: onboarding, source contributing guide, provenance/reliability policy, legal and attribution policy, standards mapping and example QGIS workflows.

## Minimum useful deliverable
Given a BNG site geometry or canvas extent, discover supported datasets, request and load only geographically relevant vector layers into themed groups with appropriate symbology, and produce a search audit. The catalogue and list of discovery-index websites remain plain-text, schema-validated and Git-versioned; maintenance can be proposed via automated pull requests.

## Early prototypes
- [ ] Review and test `prototypes/planning_snapshot.py` and `prototypes/title_boundaries.py` in the QGIS Python console before extracting shared adapters. These are reconstructed drafts, not verified copies of the original conversation scripts.

## Mandatory per-layer licensing metadata
Every layer loaded into QGIS (including temporary, cached, raster and derived layers) must carry persistent, user-visible licensing metadata in its QGIS layer metadata and machine-readable custom properties, preserved when saving or publishing where supported:
- `licence_name`, `licence_notes` (including restrictions, permitted use, attribution and redistribution conditions), and `licence_url` (official terms; additional source links where relevant).
- `licence_expiry_date`: ISO 8601 calendar date (YYYY-MM-DD), or null if no date is established. Accompany with `licence_expiry_status` (dated, no_expiry, unknown, or conditional) so unknown is never mistaken for perpetual permission.
- Record licence commencement/acquisition date and terms verification date where relevant; calculate expiry from a duration only when the applicable commencement date and terms are established. Preserve provenance and distinguish dataset-specific terms from service terms.
- Surface licence notes, links and expiry in QGIS layer properties and the search audit; flag unknown or approaching expiry, and prevent automatic activation/reuse of expired or unverified licences pending review. Public access alone does not establish reuse rights.
- Propagate applicable source licences to derived layers and retain multiple licences where necessary; do not imply that combining sources removes restrictions.
- Add these fields to the flat-file catalogue schema and test persistence across QGIS project save/reopen, exports and server publication. Existing seed entries require review and migration; do not invent expiry dates.
