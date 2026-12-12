# Proven endpoint algorithms

## Status and purpose

The three QGIS Python scripts below are user-validated working references. They establish request shapes, pagination rules and geometry handling that have worked in normal QGIS use on 11–12 December 2026.

They are **behavioral references**, not production modules. The application will extract their endpoint logic into standalone, testable Python adapters using HTTPX, Shapely, PyProj and Pyogrio. Production adapters must preserve the proven request semantics unless a fixture-backed change demonstrates why they should differ.

The scripts remain outside this repository at their original paths. SHA-256 hashes identify the exact reviewed versions:

| Script | Role | SHA-256 |
|---|---|---|
| `/Users/mh/GIS/scripts/full-planning-scrape-1.py` | Planning Data catalogue and canvas-extent sweep | `4984847f4f7787555ea8d03b38b7eaaf5c083455314fe286091289008438e186` |
| `/Users/mh/GIS/scripts/Plan-It-Scrape_(fixed_polygon).py` | PlanIt application history within a polygon | `9cd57b585bd23c322d900a5a841363c7d311350616790089d263b6d8d88fbd66` |
| `/Users/mh/GIS/scripts/title-boundaries.py` | Planning Data title-boundary retrieval and accumulation | `92f153a00c3124b02f20cbb13ae9d630e85cbe1b09df007daf0c3b88b35b310c` |

If any source script changes, review the diff and update its hash and the applicable algorithm description here. A matching hash means the algorithm was reviewed; it does not prove that an external service has remained unchanged.

## Shared invariants

All three algorithms:

- transform the search geometry to WGS84 (`EPSG:4326`) before calling the endpoint;
- use explicit request timeouts and fail on non-success HTTP responses;
- retain native returned geometry rather than synthesising polygons around points;
- materialise remote GeoJSON before adding it to the QGIS project; and
- surface endpoint and payload errors rather than silently returning partial layers.

The two Planning Data references treat a successful response with no features as empty. The PlanIt reference instead raises when no point features remain; the standalone adapter must correct that distinction and represent a successful zero-result response as empty. All standalone adapters must additionally record request parameters, retrieval time, response status, result count, truncation/coverage state, provider identity and applicable licence metadata in the briefing manifest.

## Planning Data catalogue and extent sweep

### Proven endpoints

```text
GET https://www.planning.data.gov.uk/dataset.json
GET https://www.planning.data.gov.uk/entity.geojson
```

### Proven algorithm

1. Read the current QGIS canvas extent and transform its bounding box from the canvas CRS to WGS84.
2. Encode the WGS84 rectangle as uppercase WKT with six decimal places.
3. Fetch `/dataset.json` and accept either a top-level `datasets` or `dataset` array.
4. Sort catalogue records by their display name.
5. For each dataset, request `/entity.geojson` with:

   ```text
   geometry=<WGS84 rectangle WKT>
   geometry_relation=intersects
   dataset=<dataset identifier>
   limit=100
   offset=<zero-based accumulated result count>
   ```

6. URL-encode parameters with percent encoding via `urlencode(..., quote_via=quote)`.
7. Append each `features` batch and advance `offset` by the actual batch length.
8. Stop on a batch shorter than 100 or at the explicit 10,000-result ceiling. Mark the result truncated at that ceiling.
9. Treat no features as `Empty`, not as an exception.
10. Group returned features by GeoJSON geometry type, decode each group through OGR and create separate memory layers where a dataset returns mixed geometry families.
11. Record each dataset as `Loaded`, `Truncated`, `Empty` or `Error` in a search-report layer without aborting the whole sweep.

### Production use

The full sweep proves discovery and endpoint compatibility, but the automated site briefing must query only its configured core planning datasets. Do not call every advertised dataset for every briefing. Preserve the per-dataset isolation and status reporting so one failed source does not erase successful sections.

The production adapter must also detect `count_is_capped`, bound concurrency, retry only safe transient failures with backoff, and retain an explicit coverage state. Location-filtered Planning Data searches may have service-side paging limits; narrow or subdivide the query rather than silently accepting truncation.

The catalogue response also carries dataset-level `paint-options`. The working sweep currently uses only the dataset identifier and display name, so its local QGIS layers do not apply source styling. The production extraction must retain the complete catalogue record, interpret `paint-options` using Planning Data's documented/current map semantics, and persist the source-derived and amended briefing styles separately as specified in `source-style-discovery.md`.

## PlanIt fixed-polygon application history

### Proven endpoint

```text
GET https://www.planit.org.uk/api/applics/geojson
```

Provider documentation:

- https://www.planit.org.uk/api/
- https://www.planit.org.uk/dictionary/
- https://www.planit.org.uk/acknowledgements/

### Proven search-geometry algorithm

1. Require an active QGIS polygon layer.
2. Use selected features when any are selected; otherwise use every feature in the layer.
3. Copy all non-empty geometries and create a unary union.
4. Transform the union from the source-layer CRS to WGS84.
5. Serialise the geometry as GeoJSON with eight decimal places and pass the entire GeoJSON geometry string in the `boundary` parameter.

This is the proven spatial-query form. A bbox or radius query is not a substitute until it has its own response fixture and coverage tests.

### Proven request and pagination algorithm

Use these base parameters:

```text
boundary=<WGS84 GeoJSON Polygon or MultiPolygon geometry>
pg_sz=100
compress=on
sort=name
page=<one-based page number>
```

`start_date=YYYY-MM-DD` is an optional lower date bound. The working reference sends:

```text
User-Agent: QGIS-PlanIt-Prototype/0.1
Accept: application/json
```

For each page:

1. send the request with a 90-second timeout;
2. fail with the response body on a non-success HTTP status;
3. fail if the decoded object contains an `error` member;
4. append the GeoJSON `features` batch;
5. stop when the batch is empty;
6. stop when returned `total` is present and the accumulated count reaches it;
7. otherwise stop on a short page when `total` is absent; and
8. otherwise increment the one-based page and wait one second before continuing.

### Proven response normalisation

The reference:

- retains features with native GeoJSON `Point` geometry;
- identifies property fields containing dictionaries or lists across the complete response;
- serialises those complex values to JSON strings before OGR/QGIS ingestion;
- preserves the remaining provider fields;
- clones the decoded OGR layer into an EPSG:4326 memory point layer; and
- records the API URL and unverified licensing state in layer metadata.

The reference raises `No planning application points returned` when the final point collection is empty. The standalone adapter should instead preserve a successful empty response as an explicit empty coverage state. It should preserve complex values as structured JSON in the canonical briefing model, converting them to strings only at a flat-format boundary such as a GeoPackage attribute column.

### Styling status

The reference creates a local QGIS marker and local layer metadata after retrieval. Those choices are not source-specified and are not proven cartography. The sampled PlanIt GeoJSON has no feature-level or collection-level style member. Source-style discovery and application-defined briefing styles are specified separately in `source-style-discovery.md`.

### Interpretation constraints

PlanIt results are planning-application **locations**, not application-site boundaries. The provider dictionary says a location may come from supplied coordinates or a postcode lookup. The briefing must record the available precision/provenance and must not claim that a point intersects the legal application site merely because it lies inside the selected site polygon.

Licensing, attribution, persistent caching, redistribution and commercial/client-output permissions remain unverified. The adapter may be developed and tested, but production export must surface that state and must not silently treat public API access as permission.

## Planning Data title boundaries

### Proven endpoint and parameters

```text
GET https://www.planning.data.gov.uk/entity.geojson

geometry=<WGS84 rectangle WKT, six decimal places>
geometry_relation=intersects
dataset=title-boundary
limit=100
offset=<zero-based accumulated result count>
```

### Proven retrieval algorithm

1. Capture a fresh QGIS canvas extent on every run.
2. Transform its bounding box to WGS84 and encode it as uppercase WKT with six decimal places.
3. Retrieve pages of 100 features, advancing `offset` by the batch length.
4. Stop on a short page or at 10,000 results.
5. Warn when the local ceiling is reached or the response reports `count_is_capped`.
6. Treat an empty response as a valid empty result.
7. Require every feature to have a `reference` property.
8. Deduplicate the response by stringified `reference`.
9. Decode the FeatureCollection through OGR and materialise it before the temporary file is removed.

### Proven QGIS accumulation algorithm

The reference maintains one memory layer named `Title boundaries (INSPIRE)`:

- fail if more than one layer has that name;
- require an existing layer to use the memory provider and not be in edit mode;
- require the stable `reference` field;
- build a set of existing references;
- transform incoming geometry if the layer CRS differs;
- map attributes by matching field name;
- append only previously unseen references; and
- update extents and repaint after insertion.

The standalone briefing adapter does not need a persistent QGIS memory layer, but it must retain stable-reference deduplication and native polygon geometry.

### Styling status

The reference creates a local QGIS polygon symbol after retrieval. It is not source-specified and is not proven cartography. Planning Data platform style instructions, upstream publisher styles and application-defined briefing styles are handled separately in `source-style-discovery.md`.

### Interpretation constraints

INSPIRE title polygons are candidate site boundaries for selection and briefing geometry. They are not definitive legal title plans or proof of ownership. When no suitable polygon is returned, the application must offer an explicit point buffer or user-drawn boundary rather than implying a title result.

## Extraction acceptance tests

Before replacing a reference algorithm, the standalone adapter must demonstrate:

1. equivalent encoded spatial parameters for a fixed test geometry;
2. equivalent page progression and termination using recorded response fixtures;
3. equivalent feature counts and stable identifiers;
4. preservation of native geometry and source CRS/provenance;
5. explicit empty, partial/truncated and failed states;
6. correct handling of mixed geometry types or complex properties; and
7. a manifest record containing endpoint, retrieval time, query geometry, coverage state and licensing state.

Keep a small set of permitted, redacted fixtures in the repository. Live endpoint smoke tests should be separate from deterministic fixture tests so an upstream outage does not make local unit tests nondeterministic.
