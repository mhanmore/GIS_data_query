# Source styling discovery and GeoPackage persistence

## Objective

Discover and preserve styling instructions carried by a data source without confusing them with GIS Data Query's amended cartography. Every exported GeoPackage should contain both when available:

1. the source-specified style, unchanged and with provenance; and
2. a separately named briefing style amended for geometry, scale, overlaps, accessibility and report legibility.

The source style is evidence of publisher or aggregator intent. The briefing style is an application decision. One must never overwrite or masquerade as the other.

## Initial investigation — 12 December 2026

### Planning Data

Planning Data's `/dataset.json` records include a `paint-options` field. The platform specification describes it as “Colour, opacity and other paint options for displaying the dataset on a map”. The live catalogue contained non-empty values for 40 datasets when checked. Observed keys are `colour`, `opacity`, `weight` and `type`.

For the immediate briefing datasets:

| Dataset | Planning Data `paint-options` |
|---|---|
| `article-4-direction-area` | none |
| `conservation-area` | `{"colour":"#78AA00"}` |
| `green-belt` | `{"colour":"#85994b"}` |
| `listed-building` | `{"type":"point","colour":"#F9C744"}` |
| `title-boundary` | none |
| `tree-preservation-zone` | none |
| `local-planning-authority` | none |
| `local-authority-district` | `{"colour":"#0b0c0c","weight":5,"opacity":0.1}` |
| `site-of-special-scientific-interest` | `{"colour":"#308fac"}` |
| `tree` | `{"colour":"#3B453D"}` |

These are **Planning Data platform style instructions**, and Planning Data's current map implementation consumes them. They are not necessarily styles authored by the upstream local authority or original dataset publisher. Record their provenance as `source_platform`, with Planning Data as the source. Do not call them an official LPA/publisher style unless upstream evidence establishes that.

A sampled `/entity.geojson` response contained ordinary GeoJSON `type`, `geometry` and `properties` only. It did not repeat `paint-options` and had no feature-level `style` member. Styling discovery must therefore fetch dataset metadata separately from feature retrieval.

The live geometry samples also confirmed why style selection cannot rely only on a dataset name:

- the first 100 `tree-preservation-zone` results were `MultiPolygon`; and
- the first 20 `site-of-special-scientific-interest` results were `MultiPolygon`.

These samples are evidence, not an exhaustive geometry contract. The importer must inspect actual geometry families, split incompatible mixed families when necessary, and apply an appropriate marker, line or polygon translation.

References:

- https://www.planning.data.gov.uk/dataset.json
- https://www.planning.data.gov.uk/docs
- https://digital-land.github.io/specification/dataset/dataset/
- https://github.com/digital-land/specification/blob/main/content/field/paint-options.md

### Planning Data map semantics

The current Planning Data map source code provides the missing interpretation of `paint-options`. Record the source revision/hash alongside any translation because this behavior can change independently of the dataset API.

| Input | Current platform behavior | Translation requirement |
|---|---|---|
| missing `colour` | default `#003078` | Preserve the empty source value and record the platform default separately. |
| missing `opacity` | default `0.6` | Clamp supplied values to `0..1`; record use of the default. |
| missing `weight` | default `1` | Use as the polygon/line outline width in the source-derived style. |
| `type: point` | circle layer | Translate as a point symbol, subject to validation against actual geometry. |
| no `type: point` | polygon fill/extrusion, line outline and a filtered point fallback | Inspect returned geometry and retain only compatible renderer components in QGIS. |
| point radius | interpolates from `1` at web zoom 6 to `8` at zoom 14 | Preserve the expression for MapLibre; approximate with documented scale rules in QGIS if required. |
| past non-empty `end-date` | historical colour `#AA2A16`; point opacity `0.5` | Preserve as a separate rule in the source-derived style. Note that the platform cannot vary fill-extrusion opacity per feature. |
| `title-boundary` | minimum web zoom 13 | Store the exact zoom rule; any QGIS scale conversion is a documented approximation. |

For non-point vector-tile datasets, the platform creates a colour-matched fill-extrusion layer, a line layer using `weight`, and a circle layer filtered to actual point geometries. Polygon fill opacity uses the supplied value or `0.6`; line colour and point stroke use the same supplied/default colour. This explains how the intentionally small `paint-options` object becomes a complete platform renderer.

The platform also sanitises colour and opacity values before using them in CSS/legends. Our importer must validate types and ranges rather than passing arbitrary JSON into QML, SLD, CSS or MapLibre expressions.

There are two current implementation details to preserve in the evidence record but not necessarily reproduce as intended cartography:

- the map controller can consume `weight`, but the standard map template currently forwards only `colour` and `opacity`, so configured weights fall back to `1` on that path; and
- the renderer's JavaScript fallback treats numeric opacity `0` as missing, while the legend filter accepts and clamps it to zero.

The raw `paint-options` remains authoritative evidence. A source-derived translation should apply a valid explicit `weight` and opacity consistently, while recording that this is a corrected interpretation of the platform metadata rather than a pixel-identical reproduction of these implementation quirks.

Implementation references reviewed:

- https://github.com/digital-land/digital-land.info/blob/main/assets/javascripts/defaultPaintOptions.js
- https://github.com/digital-land/digital-land.info/blob/main/assets/javascripts/MapController.js
- https://github.com/digital-land/digital-land.info/blob/main/assets/javascripts/datasetMinZoomLevels.js
- https://github.com/digital-land/digital-land.info/blob/main/application/templates/components/map/macro.jinja
- https://github.com/digital-land/digital-land.info/blob/main/application/core/filters.py

Reviewed Git blob identifiers:

| File | Blob SHA |
|---|---|
| `defaultPaintOptions.js` | `c185dd76c2ddc3a05100301bad937b301dfc0a64` |
| `MapController.js` | `538a84037d06cd6690bbf16cdb77ccbdcc89790f` |
| `datasetMinZoomLevels.js` | `773074ad7ba1e8ab707da89e7618e20746648d0f` |
| `macro.jinja` | `b4f5a2cddc54f6fc3497c1f785e612a3a1525162` |
| `filters.py` | `bc63c2b28f469a1af0e1a7e79574fa4855fb25f7` |

### Limits of the supplied guidance

Planning Data currently supplies a compact renderer seed, not a complete cartographic specification. It does not provide hatching, stippling, line-dash conventions, label rules, collision priorities, composite layer order or print-specific behavior. Its map currently relies heavily on colour, and an open accessibility issue records that patterns/textures or other non-colour indicators are needed.

Planning Data design-history notes also say hatching and other textures/patterns were being explored for differentiating layers. That is supporting design direction, not a dataset-specific source style, so it belongs in the amended briefing style rather than the preserved source translation.

Therefore:

- the faithful source-derived style should translate the current platform behavior as closely as practical;
- the briefing composite style may add patterns, boundary-only treatment, scale rules and a different layer order for legibility;
- both styles must remain in the GeoPackage; and
- legends must make clear when pattern/opacity is an application amendment rather than a supplied source instruction.

Accessibility reference:

- https://github.com/digital-land/digital-land/issues/713
- https://github.com/digital-land/provide-planning-data-design-history/blob/main/app/posts/2025-07-09-provider-service-walkthrough-part-2-walkthrough.md

### PlanIt

A sampled PlanIt `/api/applics/geojson` response contained top-level paging metadata plus standard GeoJSON features. Features contained `type`, `geometry` and `properties`; neither the collection nor the feature/property objects contained style instructions. The working QGIS script's blue point symbol is local script styling, not PlanIt styling.

Unless further PlanIt documentation or an upstream endpoint supplies a style, record source styling as `not_supplied`, not as an empty official style.

References:

- https://www.planit.org.uk/api/
- https://www.planit.org.uk/dictionary/

## Upstream discovery hierarchy

For each dataset/distribution, inspect style evidence in this order and retain every distinct source:

1. an explicit style document linked by the authoritative publisher;
2. ArcGIS REST layer metadata, especially `drawingInfo.renderer`, labels and coded domains;
3. WMS `GetCapabilities`, `GetStyles`, `GetLegendGraphic` and linked SLD;
4. downloadable QML, SLD, LYR/LYRX, legend images or cartographic guidance;
5. source-platform metadata such as Planning Data `paint-options`; and
6. no supplied style.

Do not stop at an aggregator colour if the underlying distribution exposes a richer authoritative renderer. Store each item with its own provenance and relationship.

## Style provenance model

Every captured style requires:

- stable style ID and name;
- target layer/table and geometry family;
- provenance class: `upstream_publisher`, `source_platform`, `translated_source`, or `application_composite`;
- source URL and retrieval timestamp;
- raw MIME type and unmodified content;
- SHA-256 content hash;
- source/publisher and applicable licence or reuse note;
- original CRS/scale constraints where relevant;
- translator name/version for derived QML, SLD or MapLibre forms;
- parent source-style ID for a translation or amendment;
- validation status and any unsupported constructs; and
- whether it is the GeoPackage/QGIS default.

An amended briefing style must reference its source style when one influenced it, but it remains `application_composite`.

## GeoPackage persistence

Use two complementary mechanisms in the same GeoPackage.

### Raw and portable source evidence

Store every raw source style or hint through the standard GeoPackage metadata extension:

- `gpkg_metadata` contains the exact JSON, XML, QML, SLD or other text document with its MIME type;
- `gpkg_metadata_reference` attaches it to the applicable feature table; and
- the metadata document includes or links the provenance model above.

Multiple metadata documents may reference one table, allowing the upstream style, aggregator hint and application style specification to coexist.

Where a source provides only a legend image or binary style document, preserve a hash, retrieval/provenance record and permitted embedded representation. Do not embed material whose terms prohibit redistribution.

### QGIS-usable named styles

Store QGIS-compatible translations in the GeoPackage `layer_styles` table. QGIS supports several named styles for one GeoPackage table but only one default.

Use stable names such as:

```text
source__planning-data__conservation-area
source__publisher__conservation-area
briefing__planning-constraints__v1
```

Rules:

- retain every source-derived QML/SLD as a non-default named style;
- make the reviewed briefing style the default for the report GeoPackage;
- never update a `source__...` row with amended application cartography;
- version briefing styles rather than silently replacing them;
- retain parent hashes so a user can trace a translated style to the raw metadata document; and
- test save/reopen and style switching in the pinned QGIS application.

`layer_styles` is QGIS-specific convenience; `gpkg_metadata` is the portable provenance record. Both are required for the intended deliverable.

## Briefing composite-style requirements

Source instructions are inputs, not a command to produce an illegible composite map. The briefing renderer may amend them while preserving the original alongside it.

### Geometry-aware rendering

- Inspect the actual geometry family. A tree-preservation dataset returning `MultiPolygon` requires polygon rendering even if its subject is trees.
- Split genuinely mixed point, line and polygon families into compatible layers while retaining the same source dataset identity.
- Do not convert application points into implied application-site polygons.

### Scale and visual weight

- Draw polygon features in descending area order: larger areas first and therefore below smaller areas. Calculate ordering in an appropriate metric CRS, not longitude/latitude degrees.
- Require through-visibility for area layers in the amended briefing style: use transparent fills, patterns or boundary-only rendering rather than opaque polygon fills.
- Large contextual areas such as local planning authority boundaries should normally be boundary-only with transparent fill.
- The selected site must remain visually dominant over contextual and designation layers.
- Use scale-dependent visibility and line widths; a national or authority-scale polygon must not wash out a site-scale map.

### Overlapping designations

- SSSI, conservation areas, tree-preservation zones and similar polygon constraints should use restrained hatching, stippling/speckling or other patterns plus outlines rather than competing opaque fills.
- Patterns must remain distinguishable in colour, greyscale and common colour-vision deficiencies; colour alone is insufficient.
- Define explicit layer order and pattern density so coincident designations remain legible.
- Legends must distinguish source-derived colour from application-added pattern or opacity.

### Renderer translations

The canonical composite style is renderer-independent. Translate it to:

- MapLibre layers and generated sprite/pattern assets for HTML/PDF; and
- QGIS QML/SLD-compatible renderers for the GeoPackage and QGZ.

Record unsupported or approximate translations. Visual regression fixtures must cover overlaps, MultiPolygons, large boundary layers, print output and greyscale rendering.

## Next implementation step

Add style fields to the focused catalogue schema, then extend the autonomous Planning Data sweep to retain dataset metadata before querying each layer. It should preserve raw `paint-options`, classify it as `source_platform`, record the Planning Data map-code revision used to interpret it, hash the raw value, validate it and expose it to both the GeoPackage exporter and the composite-style builder.

For each autonomously detected dataset:

1. retain the complete dataset metadata record before issuing the spatial query;
2. parse `paint-options`, preserving empty versus absent values;
3. query and inventory the actual returned geometry families;
4. build a faithful source-derived QGIS/MapLibre translation using the platform semantics above;
5. store the raw metadata and translation provenance in `gpkg_metadata`;
6. store the translated style as a named non-default `source__planning-data__<dataset>` style in `layer_styles`;
7. build and store the separate default `briefing__...` style using composite-map rules; and
8. report unsupported instructions, geometry conflicts and fallback/default use in the manifest.

Parallel discovery of upstream LPA/publisher renderers can follow without blocking the first site briefing. If a richer upstream style is found later, add it as another named source style; do not replace the preserved Planning Data translation.
