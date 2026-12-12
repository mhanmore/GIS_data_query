# National planning application APIs — priority investigation

**Priority: HIGH — early prototype.** Research snapshot: 12 December 2026.

## Objective
Reproduce spatial planning history searches comparable to Orbital Witness in the local reporting engine and QGIS export: canvas extent, selected site polygon and configurable buffer; native point geometry, LPA, reference, description of development, received/validated and decision dates, decision/status and direct LPA portal URL. Orbital Witness's actual supplier remains unconfirmed. Avoid maintaining a national scraper if a suitable upstream API exists.

## 1. UK PlanIt — first prototype
- https://www.planit.org.uk/ — Andrew Speakman (andrew@planit.org.uk).
- API documentation: https://www.planit.org.uk/api/ ; dictionary: https://www.planit.org.uk/dictionary/
- Free API access; approximately 20.8m applications, 417 authorities, 91% mapped; more than 30 authorities not current (provider figures).
- Investigate bbox, radius and arbitrary boundary searches, GeoJSON output, pagination, rate limits, incremental updates and authority coverage.
- The user-validated fixed-polygon QGIS algorithm successfully queries `https://www.planit.org.uk/api/applics/geojson` with a WGS84 GeoJSON `boundary`, `pg_sz=100`, one-based `page`, `compress=on` and `sort=name`. It follows the returned `total`, falls back to short-page termination, waits one second between pages and preserves returned point geometry. Treat this polygon algorithm as the proven baseline; radius and bbox variants still require separate fixtures.
- Candidate fields: reference, uid, description, start_date, decided_date, app_state, url, area_name, address, location, last_scraped, last_different, name. Verify against actual payload.
- Free access does not establish commercial reuse rights. Check acknowledgements, licence, caching, redistribution, attribution and expiry; contact maintainer if necessary.

## 2. Idox / emapsite — priority commercial comparator
https://www.emapsite.com/digital-maps-and-data/address-data/planning-applications/
- Supplier claims 19.6m+ applications, 437 authorities, 96% of published applications, over 20 years of history, daily collection and overnight publication.
- 45 standardised fields including references, descriptions, URLs, dates and status; geolocation and UPRN linkage where appropriate.
- WFS, WMS, Esri Feature Service, REST Query API and CSV export. WFS particularly attractive for native QGIS integration; REST for controlled AOI snapshots.
- Request free trial, field dictionary, endpoint documentation, coverage/freshness by LPA and pricing for low-volume professional GIS use.
- No verified planning-specific tariff. Related (not equivalent) emapsite View Custom G-Cloud 14 pricing lists annual usage tiers £1,999 / £4,999 / £9,999 / enterprise POA; do not assume planning data is included or priced identically. https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-14/documents/92425/983887999988946-pricing-document-2024-05-03-1522.pdf
- Ask whether per-query, per-feature, area-based or annual licensing is available and whether local persistent storage, client maps and derived outputs are permitted.

## 3. Searchland
https://searchland.co.uk/our-apis/planning-applications
- Claims 23.9m applications since 1990 and 500k+ appeals; daily refresh with up to two days' lag. Includes site geometry, documents, applicants, case officers and development attributes.
- API pricing on request. Standard GUI licence starts £195/user/month paid annually (£2,340/year); API is a separate paid add-on, not assumed included. https://searchland.co.uk/pricing

## 4. Landmark / Barbour ABI
https://www.landmark.co.uk/products/planning-api/
https://www.landmark.co.uk/products/planning-api/planning-api-documentation/
- REST API with point/radius and attribute searches; daily updates; free preview searches within commercial access, paid full-record views or annual unlimited subscription. Repeat view within 90 days does not consume another credit.
- Two-week trial advertised on product page; G-Cloud listing describes a more restricted five-day regional trial. Confirm terms.
- Product page claims history from 1997; technical docs say API starts 1 January 2017. Resolve before purchase.
- Unit and subscription prices not verified. G-Cloud listing includes pricing document: https://www.applytosupply.digitalmarketplace.service.gov.uk/g-cloud/services/652384765598866

## 5. LandTech / LandHawk
- https://land.tech/landtech-datasets — investigate national planning dataset, API access, update frequency, geometry and quotation.
- https://landhawk.uk/ — investigate Idox group offerings and whether same upstream dataset; pricing unverified.

## Priority implementation checklist
- User testing on 12 December established that the fixed-polygon PlanIt request, QGIS temporary point layer, Planning Data catalogue/extent sweep and paged title-boundary request work. Their exact algorithms and source hashes are recorded in `docs/proven-endpoint-algorithms.md`. Capture permitted response payloads as fixtures when extracting the standalone adapters. Render metadata in report popups with external LPA links.
- [x] Document the reproducible PlanIt polygon request, paging, error handling and complex-field normalisation.
- [ ] Capture permitted PlanIt response fixtures and separately verify bbox and radius variants.
- [ ] Implement standalone Python adapter using native returned geometry; transform AOI to API CRS, buffer site in appropriate metric CRS. Existing QGIS tests inform fixtures.
- [ ] Preserve source IDs, deduplicate on stable provider ID, record source CRS and geolocation precision (postcode centroids vs site coordinates).
- [ ] Test recent and historic records against several LPAs; distinguish empty results from stale/incomplete coverage.
- [ ] Compare sample records with Orbital Witness: exact coordinates, unusual geolocation errors, URLs, dates and missing records. Common errors may indicate shared upstream source, not proof.
- [ ] Request Idox trial and quote; compare Searchland and Landmark if needed.
- [x] Add the verified Planning Data and PlanIt prototype endpoints to the flat source catalogue, including paging, query and style-provenance metadata.
- [ ] Apply fallback QGIS and MapLibre styles by decision/status, with clickable portal links; keep them distinct from source-supplied styling.
- [ ] Record licensing notes, licence URL and expiry date on each loaded layer; distinguish unknown expiry from perpetual rights. Check persistent GeoPackage/SpatiaLite caching and commercial/client output permissions before enabling.
- [ ] Record coverage, freshness, rate limits and retrieval timestamp in layer metadata; no negative-search assurance without coverage validation.
