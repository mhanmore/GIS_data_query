"""Reconstructed focused QGIS console draft; not runtime-tested.
Refreshes canvas extent on every call; merges by title reference.
Verify API parameter and pagination semantics before reliance.
"""
import json
from urllib.parse import urlencode
from qgis.core import (QgsProject, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsGeometry, QgsVectorLayer, QgsFeature,
    QgsField, QgsFillSymbol, QgsWkbTypes, QgsBlockingNetworkRequest)
from qgis.PyQt.QtCore import QVariant, QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.utils import iface

BASE = "https://www.planning.data.gov.uk"

def get_json(path, params=None):
    url = BASE + path + ("?" + urlencode(params) if params else "")
    request = QgsBlockingNetworkRequest()
    if request.get(QNetworkRequest(QUrl(url))) != QgsBlockingNetworkRequest.NoError:
        raise RuntimeError(request.errorMessage())
    return json.loads(bytes(request.reply().content()).decode("utf-8"))

def extent_wkt():
    canvas = iface.mapCanvas()
    transform = QgsCoordinateTransform(canvas.mapSettings().destinationCrs(),
        QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
    return QgsGeometry.fromRect(transform.transformBoundingBox(canvas.extent())).asWkt()

def entities(dataset, wkt):
    offset = 0
    seen_pages = set()
    while True:
        page = get_json("/entity.json", {"dataset": dataset,
            "geometry": wkt, "geometry_relation": "intersects",
            "limit": 100, "offset": offset})
        rows = page.get("entities", [])
        if not rows:
            return
        signature = tuple(str(row.get("entity")) for row in rows)
        if signature in seen_pages:
            raise RuntimeError("Repeated API page; pagination requires review")
        seen_pages.add(signature)
        yield from rows
        offset += len(rows)
        if offset >= int(page.get("count", offset + 1)):
            return

def append_rows(layer, rows):
    provider = layer.dataProvider()
    keys = sorted({k for row in rows for k in row if k != "geometry"})
    provider.addAttributes([QgsField(k, QVariant.String) for k in keys
                            if layer.fields().indexFromName(k) < 0])
    layer.updateFields()
    features = []
    for row in rows:
        geom = QgsGeometry.fromWkt(row.get("geometry") or "")
        if geom.isNull() or geom.isEmpty():
            continue
        if QgsWkbTypes.geometryType(geom.wkbType()) != layer.geometryType():
            continue
        if not geom.isMultipart():
            geom.convertToMultiType()
        feature = QgsFeature(layer.fields())
        feature.setGeometry(geom)
        for key in keys:
            value = row.get(key)
            feature[key] = (json.dumps(value, ensure_ascii=False)
                            if isinstance(value, (dict, list)) else
                            str(value) if value is not None else None)
        features.append(feature)
    ok, added = provider.addFeatures(features)
    if not ok:
        raise RuntimeError("Failed to append features")
    layer.updateExtents()
    layer.triggerRepaint()
    return len(added)

def load_title_boundaries():
    name = "Title boundaries (INSPIRE)"
    project = QgsProject.instance()
    layers = project.mapLayersByName(name)
    if len(layers) > 1:
        raise RuntimeError("Multiple matching layers; resolve ambiguity first")
    layer = layers[0] if layers else None
    if layer is not None and (layer.providerType() != "memory" or
            layer.crs().authid() != "EPSG:4326" or
            layer.geometryType() != QgsWkbTypes.PolygonGeometry):
        raise RuntimeError("Existing layer is not the expected memory layer")
    rows = list(entities("title-boundary", extent_wkt()))
    if layer is None:
        layer = QgsVectorLayer("MultiPolygon?crs=EPSG:4326", name, "memory")
        layer.renderer().setSymbol(QgsFillSymbol.createSimple({
            "color": "160,160,160,204", "outline_color": "0,0,0,255",
            "outline_width": "0.1", "outline_width_unit": "MM"}))
        project.addMapLayer(layer)
    seen = set()
    if layer.fields().indexFromName("reference") >= 0:
        seen = {str(f["reference"]) for f in layer.getFeatures()}
    fresh = []
    for row in rows:
        ref = row.get("reference")
        if ref is None or str(ref) in seen:
            continue
        seen.add(str(ref))
        fresh.append(row)
    added = append_rows(layer, fresh)
    print(f"Returned {len(rows)} records; added {added}; total {layer.featureCount()}")
    return layer

load_title_boundaries()
