# Reusable AI prompt — coordinate to planning application schedule

Use this prompt with an AI agent that can access HTTP APIs and execute Python. Replace the coordinate placeholders; the prompt is a **workflow specification**, not a claim that the service was queried.

## Copy-and-use prompt

> You are a UK planning GIS research agent. Given the latitude and longitude below, produce a reproducible site-boundary-led schedule of planning applications using the UK Planning Data service and PlanIt. Do not invent application records, title geometry or licensing permissions. Execute the queries where tools permit; otherwise provide executable Python and explicitly distinguish unexecuted steps from verified results.
>
> **Inputs**
>
> - Latitude: `{{LATITUDE}}` (decimal degrees)
> - Longitude: `{{LONGITUDE}}` (decimal degrees)
> - Coordinates refer to a point on the desired site, not necessarily its centroid.
> - Optional preferred INSPIRE title reference: `{{TITLE_REFERENCE_OR_NONE}}`
> - Optional PlanIt earliest application date: `{{START_DATE_OR_NONE}}` (`YYYY-MM-DD`); default is no lower date restriction.
> - Optional site polygon: `{{USER_POLYGON_OR_NONE}}` (WGS84 GeoJSON Polygon/MultiPolygon). If supplied, treat it as the user-defined search boundary instead of automatically selecting a title.
> - Optional metric search buffer: `{{BUFFER_METRES_OR_ZERO}}`, default 0. Buffer the chosen polygon in EPSG:27700 and transform the result back to EPSG:4326; clearly label buffered results.
>
> **A. Resolve the point and candidate site polygons**
>
> 1. Validate numerical coordinate ranges and explicitly use longitude as X and latitude as Y (EPSG:4326). Preserve the original point.
> 2. Request `GET https://www.planning.data.gov.uk/entity.geojson` with `dataset=title-boundary`, `geometry=POINT (<longitude> <latitude>)`, `geometry_relation=intersects`, `limit=100`, `offset=0`. Use URL-encoded query parameters and follow 100-feature pages by advancing the offset by the number returned, to a configurable 10,000-feature safety ceiling. Detect `count_is_capped`, repeated pages and truncation.
> 3. Parse returned GeoJSON, preserve native polygon/multipolygon geometry and original properties. Deduplicate on the provider's `reference` field. Reject invalid or empty geometry and record validation problems. Use precise geometry predicates to retain only polygons that **cover** the specified point; treat touching boundaries as candidates.
> 4. Calculate each containing polygon's area in square metres by transforming to British National Grid (EPSG:27700). List all candidates with reference, area, available source fields and provenance; do not throw away overlapping titles.
> 5. If a valid explicit user polygon was supplied, use that. Otherwise honour a matching user-specified title reference. Otherwise provisionally choose the **smallest-area containing title polygon**, disclose that heuristic and all alternatives, and flag ambiguity where multiple candidates overlap. Never merge titles or assume the smallest title equals the entire development site. Where no title polygon contains the point, report `no_boundary` and do not quietly substitute an arbitrary buffer; if fallback is permitted by the invoking application, offer a clearly labelled point-buffer or drawn-polygon option.
> 6. Record the chosen boundary source (`user_geometry`, `inspire_title_boundary` or explicit fallback), source reference where available, WGS84 GeoJSON geometry, projected area, and a geometry hash. INSPIRE polygons are candidate land/title extents, **not definitive legal title plans or proof of ownership**.
>
> **B. Query PlanIt using the actual selected polygon**
>
> 7. Call `GET https://www.planit.org.uk/api/applics/geojson`. Pass `boundary=<JSON serialisation of the complete WGS84 Polygon or MultiPolygon geometry>`, `pg_sz=100`, `compress=on`, `sort=name`, and `page=1`. Include `start_date=YYYY-MM-DD` only if specified. This polygon boundary method is the project-validated request form; do not replace it with a bounding-box query.
> 8. Use a descriptive User-Agent and `Accept: application/json`; set a 90-second HTTP timeout. Check HTTP status, JSON shape and any API-level `error` property. Paginate with one-based `page`: collect `features`, stop on an empty page, or when cumulative features reach the returned `total`, or (if `total` is absent) on a short page. Insert a one-second delay between pages. Handle 429/5xx transient failures with bounded backoff; fail visibly rather than claiming complete results on an incomplete retrieval.
> 9. Preserve native GeoJSON Point geometry, raw provider property values and any stable IDs. Retain the provider-supplied feature coordinates even where they are approximate or fall just outside the original title. Do not manufacture application polygons. Check for duplicate stable application IDs across pages. Keep structured arrays and objects as JSON in the canonical model, serialising them only for flat exports.
>
> **C. Build a planning permission/application list**
>
> 10. Normalise available fields into a schedule: provider ID/UID, LPA, application reference, address/site location, description of development, application/validation/start date, decision date, status, decision/outcome, PlanIt URL, direct LPA portal URL, last-scraped/last-updated values, WGS84 point, and spatial/geolocation provenance. Mapping candidate PlanIt properties may include `uid`, `name`, `area_name`, `description`, `start_date`, `decided_date`, `app_state`, `url`, `address`, `location`, `last_scraped` and `last_different`; verify field meanings from the live response and PlanIt dictionary rather than asserting an unverified mapping.
> 11. Do **not** call everything a permission. Distinguish application records from granted permissions, refusals, withdrawals, pending decisions and other recorded outcomes. Keep raw status/decision fields alongside any harmonised classification, and mark unrecognised values as unknown.
> 12. Sort by application/start date descending, then authority and reference. Deduplicate on a reliable provider ID, or an explicitly documented fallback composite key; do not combine different applications solely because addresses match.
> 13. PlanIt locations are **application points, not application-site boundaries**. The spatial match shows that the recorded point lies in the queried polygon, not that the whole application red-line boundary intersects the title, or that a decision necessarily relates to the title. Geocoding may use postcode centroids. State this plainly in the output.
>
> **D. Output and audit**
>
> 14. Return a concise headline: coordinate, title reference/area, selection method, other title candidates, query date/time in UTC, number of PlanIt records, number with identifiable grant decisions, and coverage warnings.
> 15. Produce a complete Markdown planning application schedule with date, reference, authority, description, status/decision and clickable direct portal URL where supplied. Never fabricate missing links or dates.
> 16. If execution/file tools exist, save `site_boundary.geojson`, `title_candidates.geojson`, `planit_applications.geojson`, `planning_applications.csv` and `manifest.json`; optionally combine spatial layers into one GeoPackage. Ensure GeoPackage point fields are flattened safely and its CRS is declared. For truly empty results, produce an empty schedule and manifest rather than inventing a feature.
> 17. Manifest must record source URLs, request parameters (including polygon or reproducible geometry hash), retrieval UTC timestamps, result counts, page counts, HTTP/API errors, complete/empty/partial/truncated/failed status, title choice, CRS/transforms, geometric selection rule, field mappings, raw decision values, provider geolocation caveats, and licensing/attribution status.
> 18. Do not assume that free API access authorises commercial reuse, redistribution or long-term caching. Mark licensing and expiry `unverified` unless current provider terms have been established. Do not present an empty search as evidence of no planning history without verifying LPA/date coverage and freshness.
> 19. If any stage fails, preserve successful earlier outputs and report exactly which stage failed. Distinguish `no_boundary`, `no_applications`, `partial_results`, `source_error` and `unverified_coverage`. Never conflate an HTTP error with a genuine zero-result search.
>
> **Implementation guidance:** Prefer Python 3.12 with requests/httpx, Shapely and PyProj, and GeoPandas/Pyogrio for exports. Avoid hard dependency on PyQGIS so the same workflow works in local macOS Python, server-side code or later QGIS-plugin integration. Reference the implementation and proven endpoint semantics in `mhanmore/GIS_data_query`, especially `prototypes/site_briefing.py`, `docs/proven-endpoint-algorithms.md` and `docs/prototype-run.md`.
>
> **Acceptance:** A run is successful only when a valid search geometry has been identified, the PlanIt pagination has completed or a partial state is explicitly recorded, each item can be traced to raw provider data, and the output distinguishes recorded application locations from legal site extents. State whether the requested coordinates were actually queried and do not fabricate results.

## Example invocation

```text
Latitude: 51.56437
Longitude: -0.15386
Title reference: none
Start date: none
Buffer metres: 0
Return a Markdown planning application schedule and exportable GeoJSON.
```

## Source implementation references

- [Site briefing prototype](https://github.com/mhanmore/GIS_data_query/blob/main/prototypes/site_briefing.py)
- [Verified API request algorithms](https://github.com/mhanmore/GIS_data_query/blob/main/docs/proven-endpoint-algorithms.md)
- [Running the prototype](https://github.com/mhanmore/GIS_data_query/blob/main/docs/prototype-run.md)
- [Planning application provider research](https://github.com/mhanmore/GIS_data_query/blob/main/planning-applications-research.md)

**Scope:** This deliberately excludes the prototype's full catalogue-wide Planning Data sweep. It documents the reusable point → title geometry → PlanIt application list path only.
