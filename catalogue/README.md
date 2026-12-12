# Source registry design

The source registry will be plain text, tracked in Git, with schema validation and auditable AI-proposed changes.

## Registry format
Use the existing **NDJSON (one record per line)** registry for minimal Git diffs, stable IDs and machine edits. Data-source entries and discovery-index entries should either share a `kind` discriminator or use separate files with equivalent provenance fields. Do not mix mutable runtime health status with authoritative source metadata; health-check outputs are generated artefacts unless a reviewed maintenance proposal updates the canonical registry.

## Conceptual entries
- `kind: index`: discovery website, API catalogue, feed, sitemap, index API, coverage/jurisdiction, publisher, how to discover datasets, update cadence.
- `kind: dataset`: persistent dataset identifier, official title, publisher, geography, metadata URL, service distributions, source lineage, licensing, provenance and update status.
- `kind: service`: access endpoint, protocol, collection/layer identifier, query capabilities, CRS, format, authentication, rate limit, style metadata.

Prefer mappings to **DCAT 3** for catalogues/datasets/distributions and **UK GEMINI / ISO 19115** for geospatial metadata. Keep application-specific metadata in clearly named extensions. Avoid treating the Planning Data schema as a universal national schema: apply its conventions to relevant planning datasets and preserve the original source model elsewhere.

## Proposed source discovery indexes
- https://www.data.gov.uk/
- https://www.api.gov.uk/gds/data-gov-uk/
- https://www.planning.data.gov.uk/
- https://www.planning.data.gov.uk/guidance/specifications/
- https://environment.data.gov.uk/
- https://naturalengland-defra.opendata.arcgis.com/
- https://www.bgs.ac.uk/technologies/web-services/api/
- https://historicengland.org.uk/listing/the-list/data-downloads/
- https://www.miningremediation.gov.uk/
- https://www.ordnancesurvey.co.uk/products/open-data
- https://geo.nls.uk/maps/api/nls/
- https://www.gov.uk/government/publications/uk-geospatial-data-standards-register/national-geospatial-data-standards-register
- https://www.gov.uk/government/publications/data-standards-authority-standards-catalogue/standards-catalogue

These are **seed index candidates**, not assertions that each URL is an API or a verified, freely reusable dataset. Confirm access, terms, machine readability and coverage during onboarding.

## Maintenance proposal workflow
1. Fetch an index through its supported API/feed/catalogue, or crawl publicly accessible pages where permitted.
2. Extract candidate entries with evidence URLs and timestamps.
3. Validate against schema and existing stable IDs; flag ambiguity rather than inventing fields.
4. Test endpoint capabilities, licensing and actual coverage independently.
5. Produce a human-readable GitHub PR with additions, removals, suspected replacements and provenance; do not silently activate or delete sources.
6. Keep a reproducible snapshot and explicit last successful / last failed check.

## Standards references
- UK Geospatial Data Standards Register: https://www.gov.uk/government/publications/uk-geospatial-data-standards-register/national-geospatial-data-standards-register
- Government DCAT 3 recommendation: https://www.gov.uk/government/publications/recommended-open-standards-for-government/using-metadata-to-describe-data-assets-in-a-data-catalogue
- Geospatial metadata (UK GEMINI): https://www.gov.uk/government/publications/making-your-geospatial-data-easy-to-find-metadata-best-practice-guide-for-data-publishers/making-your-data-easy-to-find-metadata-best-practice-guide-for-data-publishers
- Planning Data guidance: https://www.planning.data.gov.uk/guidance/specifications/
- API standards: https://www.gov.uk/guidance/gds-api-technical-and-data-standards

## Mandatory per-layer licensing metadata
Every retrieved layer (including cached, raster and derived layers) must carry persistent licensing metadata in the canonical snapshot and report manifest, propagated to GeoPackage metadata and QGIS layer metadata/custom properties where supported:
- `licence_name`, `licence_notes` (including restrictions, permitted use, attribution and redistribution conditions), and `licence_url` (official terms; additional source links where relevant).
- `licence_expiry_date`: ISO 8601 calendar date (YYYY-MM-DD), or null if no date is established. Accompany with `licence_expiry_status` (dated, no_expiry, unknown, or conditional) so unknown is never mistaken for perpetual permission.
- Record licence commencement/acquisition date and terms verification date where relevant; calculate expiry from a duration only when the applicable commencement date and terms are established. Preserve provenance and distinguish dataset-specific terms from service terms.
- Surface licence notes, links and expiry in QGIS layer properties and the search audit; flag unknown or approaching expiry, and prevent automatic activation/reuse of expired or unverified licences pending review. Public access alone does not establish reuse rights.
- Propagate applicable source licences to derived layers and retain multiple licences where necessary; do not imply that combining sources removes restrictions.
- Add these fields to the flat-file catalogue schema and test persistence across QGIS project save/reopen, exports and server publication. Existing seed entries require review and migration; do not invent expiry dates.

## Reporting extensions
Add dataset-specific spatial query rules, buffers, coverage evidence, report section, source-style discovery, rendering order, opacity/blend/pattern rules and export permissions. Keep the raw source-specified style and its provenance distinct from the amended, renderer-independent briefing style.

Every report GeoPackage must preserve both in the data source when a source style exists: raw style documents/hints and provenance through `gpkg_metadata`/`gpkg_metadata_reference`, plus separately named QGIS-compatible source and briefing styles in `layer_styles`. Only the reviewed briefing style is the default; source styles remain selectable and must never be overwritten by application amendments. See `../docs/source-style-discovery.md`.
