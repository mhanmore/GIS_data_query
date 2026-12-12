"""Reconstructed exploratory QGIS console draft; not runtime-tested.
Run from the QGIS Python console editor. Network calls are synchronous;
the eventual plugin must use cancellable background tasks.
Verify Planning Data API parameter and pagination semantics before reliance.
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

def load_planning_snapshot():
    wkt = extent_wkt()
    project = QgsProject.instance()
    group = project.layerTreeRoot().addGroup("Planning Data snapshot")
    catalogue = get_json("/dataset.json")
    datasets = catalogue.get("datasets", []) if isinstance(catalogue, dict) else catalogue
    report = QgsVectorLayer("None", "Planning Data search audit", "memory")
    provider = report.dataProvider()
    provider.addAttributes([QgsField("dataset", QVariant.String),
        QgsField("status", QVariant.String), QgsField("count", QVariant.Int),
        QgsField("detail", QVariant.String)])
    report.updateFields()
    for entry in datasets:
        dataset = entry.get("dataset")
        if not dataset:
            continue
        count, status, detail = 0, "searched", ""
        try:
            rows = list(entities(dataset, wkt))
            for kind, uri in [(QgsWkbTypes.PointGeometry, "MultiPoint"),
                              (QgsWkbTypes.LineGeometry, "MultiLineString"),
                              (QgsWkbTypes.PolygonGeometry, "MultiPolygon")]:
                subset = [r for r in rows if QgsWkbTypes.geometryType(
                    QgsGeometry.fromWkt(r.get("geometry") or "").wkbType()) == kind]
                if not subset:
                    continue
                layer = QgsVectorLayer(uri + "?crs=EPSG:4326",
                    dataset + " (" + uri + ")", "memory")
                count += append_rows(layer, subset)
                project.addMapLayer(layer, False)
                group.addLayer(layer)
            if count != len(rows):
                status, detail = "partial", "Some returned records lacked supported geometry"
        except Exception as exc:
            status, detail = "error", str(exc)
        feature = QgsFeature(report.fields())
        feature.setAttributes([dataset, status, count, detail])
        provider.addFeatures([feature])
        print(dataset, status, count, detail)
    project.addMapLayer(report, False)
    group.addLayer(report)

load_planning_snapshot()
