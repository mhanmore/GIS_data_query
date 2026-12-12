"""Reconstructed exploratory QGIS console draft; not runtime-tested.
Run from the QGIS Python console editor. Network calls are synchronous;
the eventual plugin must use cancellable background tasks.
Verify Planning Data API parameter and pagination semantics before reliance.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import processing
from urllib.parse import urlencode
from qgis.core import (QgsProject, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsGeometry, QgsVectorLayer, QgsFeature,
    QgsField, QgsFillSymbol, QgsWkbTypes, QgsBlockingNetworkRequest)
from qgis.PyQt.QtCore import QVariant, QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.utils import iface

BASE = "https://www.planning.data.gov.uk"

def get_bytes(path, params=None):
    url = BASE + path + ("?" + urlencode(params) if params else "")
    request = QgsBlockingNetworkRequest()
    if request.get(QNetworkRequest(QUrl(url))) != QgsBlockingNetworkRequest.NoError:
        raise RuntimeError(request.errorMessage())
    return bytes(request.reply().content())

def get_json(path, params=None):
    return json.loads(get_bytes(path, params))

def extent_wkt():
    canvas = iface.mapCanvas()
    transform = QgsCoordinateTransform(canvas.mapSettings().destinationCrs(),
        QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
    return QgsGeometry.fromRect(transform.transformBoundingBox(canvas.extent())).asWkt()

def native_layers(dataset, wkt):
    """Read GeoJSON pages through QGIS/OGR, then merge into memory."""
    with TemporaryDirectory(prefix="planning-data-") as directory:
        offset = 0
        seen_pages = set()
        by_type = {}
        while True:
            raw = get_bytes("/entity.geojson", {"dataset": dataset,
                "geometry": wkt, "geometry_relation": "intersects",
                "limit": 100, "offset": offset})
            page = json.loads(raw)
            if page.get("type") != "FeatureCollection":
                raise RuntimeError("Expected a GeoJSON FeatureCollection")
            rows = page.get("features", [])
            if not rows:
                break
            signature = json.dumps(rows, sort_keys=True)
            if signature in seen_pages:
                raise RuntimeError("Repeated API page; pagination requires review")
            seen_pages.add(signature)
            path = Path(directory) / f"page_{offset}.geojson"
            path.write_bytes(raw)
            # OGR handles geometry and attribute decoding. Separate mixed
            # geometry families using the native QGIS processing algorithm.
            source = QgsVectorLayer(str(path), dataset, "ogr")
            if not source.isValid():
                raise RuntimeError("QGIS could not open GeoJSON page")
            result = processing.run("native:filterbygeometry", {
                "INPUT": source, "POINTS": "memory:",
                "LINES": "memory:", "POLYGONS": "memory:",
                "NO_GEOMETRY": "memory:"})
            if result["NO_GEOMETRY"].featureCount():
                raise RuntimeError("GeoJSON page contains non-spatial records")
            for output in ("POINTS", "LINES", "POLYGONS"):
                layer = result[output]
                if layer.featureCount():
                    by_type.setdefault(output, []).append(layer)
            offset += len(rows)
            count = page.get("count")
            if isinstance(count, int) and offset >= count:
                break
        for kind, layers in by_type.items():
            merged = processing.run("native:mergevectorlayers", {
                "LAYERS": layers, "CRS": QgsCoordinateReferenceSystem("EPSG:4326"),
                "OUTPUT": "memory:"})["OUTPUT"]
            merged.setName(f"{dataset} ({kind.lower()})")
            yield merged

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
            for layer in native_layers(dataset, wkt):
                count += layer.featureCount()
                project.addMapLayer(layer, False)
                group.addLayer(layer)
        except Exception as exc:
            status, detail = "error", str(exc)
        feature = QgsFeature(report.fields())
        feature.setAttributes([dataset, status, count, detail])
        provider.addFeatures([feature])
        print(dataset, status, count, detail)
    project.addMapLayer(report, False)
    group.addLayer(report)

load_planning_snapshot()
