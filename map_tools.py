"""
Herramientas de mapa de VaquerosGIS:
  - Ficha del punto: clic en el mapa y dice dónde estás (municipio,
    localidad más cercana, altitud, distrito de riego).
  - Cortina: compara la capa de arriba de la comparación con la de abajo
    moviendo el ratón.
"""
import os

from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPen
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsGeometry,
    QgsMapRendererParallelJob,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsSpatialIndex,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvasItem, QgsMapTool, QgsMapToolEmitPoint, QgsVertexMarker

PLUGIN_DIR = os.path.dirname(__file__)
GPKG = os.path.join(PLUGIN_DIR, 'data', 'tamaulipas_base.gpkg')
DEM = os.path.join(PLUGIN_DIR, 'data', 'tamaulipas_dem.tif')
DATA_CRS = 'EPSG:32614'


# ---------------------------------------------------------------------------
class PointInfo:
    """Consulta de un punto contra los datos del plugin. Se separa de la
    herramienta de mapa para poder probarla sin la interfaz."""

    def __init__(self):
        self.muni = QgsVectorLayer(f'{GPKG}|layername=municipios', 'm', 'ogr')
        self.locpoly = QgsVectorLayer(f'{GPKG}|layername=localidades_poligono', 'lp', 'ogr')
        self.dr = QgsVectorLayer(f'{GPKG}|layername=distritos_riego', 'd', 'ogr')
        self.loc = QgsVectorLayer(f'{GPKG}|layername=localidades_punto', 'l', 'ogr')
        self.dem = QgsRasterLayer(DEM, 'dem', 'gdal')
        self._loc_index = None
        self._loc_feats = None
        self.crs = QgsCoordinateReferenceSystem(DATA_CRS)

    def _locs(self):
        if self._loc_index is None:
            self._loc_feats = {f.id(): f for f in self.loc.getFeatures()}
            self._loc_index = QgsSpatialIndex()
            for f in self._loc_feats.values():
                self._loc_index.addFeature(f)
        return self._loc_index, self._loc_feats

    @staticmethod
    def _containing(layer, pt):
        g = QgsGeometry.fromPointXY(pt)
        req = QgsFeatureRequest().setFilterRect(QgsRectangle(pt.x(), pt.y(), pt.x(), pt.y()))
        return [f for f in layer.getFeatures(req) if f.geometry().contains(g)]

    def query(self, pt):
        """pt en EPSG:32614. Devuelve una lista de (etiqueta, valor)."""
        rows = []
        munis = self._containing(self.muni, pt)
        rows.append(('Municipio', munis[0]['name'] if munis else
                     'fuera de Tamaulipas'))
        if self.dem.isValid():
            val, ok = self.dem.dataProvider().sample(pt, 1)
            rows.append(('Altitud', f'{val:.0f} m (MDE de unos 90 m)' if ok
                         else 'sin dato'))
        if not munis:
            rows.append(('Coordenadas UTM 14N', f'{pt.x():.0f} E, {pt.y():.0f} N'))
            return rows
        inside = self._containing(self.locpoly, pt)
        if inside:
            rows.append(('Dentro de la localidad', inside[0]['name']))
        idx, feats = self._locs()
        near = idx.nearestNeighbor(pt, 1)
        if near and not inside:
            f = feats[near[0]]
            d = f.geometry().asPoint().distance(pt)
            rows.append(('Localidad más cercana',
                         f'{f["name"]} (a {d / 1000:.1f} km)'))
        drs = self._containing(self.dr, pt)
        if drs:
            f = drs[0]
            rows.append(('Distrito de riego', f'{f["id_dr"]} {f["nom_dr"]}'))
        else:
            rows.append(('Distrito de riego', 'no'))
        rows.append(('Coordenadas UTM 14N', f'{pt.x():.0f} E, {pt.y():.0f} N'))
        return rows


class PointInfoTool(QgsMapToolEmitPoint):
    def __init__(self, canvas):
        super().__init__(canvas)
        self.canvas = canvas
        self.info = PointInfo()
        self.marker = None
        self.box = None
        self.canvasClicked.connect(self.on_click)
        self.setCursor(Qt.WhatsThisCursor)

    def on_click(self, point, button):
        tr = QgsCoordinateTransform(self.canvas.mapSettings().destinationCrs(),
                                    self.info.crs, QgsProject.instance())
        pt = tr.transform(point)
        if self.marker is None:
            self.marker = QgsVertexMarker(self.canvas)
            self.marker.setIconType(QgsVertexMarker.ICON_CROSS)
            self.marker.setColor(QColor('#d97706'))
            self.marker.setIconSize(14)
            self.marker.setPenWidth(3)
        self.marker.setCenter(point)
        lonlat = QgsCoordinateTransform(
            self.info.crs, QgsCoordinateReferenceSystem('EPSG:4326'),
            QgsProject.instance()).transform(pt)
        rows = self.info.query(pt)
        rows.append(('Lat, lon', f'{lonlat.y():.5f}, {lonlat.x():.5f}'))
        html = '<table>' + ''.join(
            f'<tr><td><b>{k}</b>&nbsp;&nbsp;</td><td>{v}</td></tr>'
            for k, v in rows) + '</table>'
        if self.box is None:
            self.box = QMessageBox(self.canvas.window())
            self.box.setWindowTitle('VaquerosGIS: ficha del punto')
            self.box.setModal(False)
            self.box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.box.setText(html)
        self.box.show()
        self.box.raise_()

    def deactivate(self):
        if self.marker is not None:
            self.canvas.scene().removeItem(self.marker)
            self.marker = None
        if self.box is not None:
            self.box.close()
        super().deactivate()


# ---------------------------------------------------------------------------
class SwipeItem(QgsMapCanvasItem):
    """Pinta una capa sobre el lienzo, recortada a la izquierda de x."""

    def __init__(self, canvas):
        super().__init__(canvas)
        self.canvas = canvas
        self.layer = None
        self.image = None
        self.x = None
        self.job = None
        self.setZValue(-1)  # por debajo de marcadores y herramientas
        canvas.mapCanvasRefreshed.connect(self.render)

    def set_layer(self, layer):
        self.layer = layer
        self.render()

    def render(self):
        if self.layer is None:
            return
        if self.job is not None:
            try:
                self.job.cancelWithoutBlocking()
            except Exception:
                pass
        ms = self.canvas.mapSettings()
        ms.setLayers([self.layer])
        ms.setBackgroundColor(QColor(0, 0, 0, 0))
        job = QgsMapRendererParallelJob(ms)
        job.finished.connect(lambda j=job: self._done(j))
        self.job = job
        job.start()

    def _done(self, job):
        if job is not self.job:  # un render viejo que ya no sirve
            return
        self.image = job.renderedImage()
        self.setRect(self.canvas.extent())
        self.update()

    def paint(self, painter, *args):
        if self.image is None or self.x is None:
            return
        w = self.canvas.width()
        h = self.canvas.height()
        ratio = self.image.width() / max(w, 1)
        x = max(0, min(self.x, w))
        painter.drawImage(QRectF(0, 0, x, h), self.image,
                          QRectF(0, 0, x * ratio, h * ratio))
        pen = QPen(QColor('#ffffff'))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.drawLine(int(x), 0, int(x), h)

    def remove(self):
        try:
            self.canvas.mapCanvasRefreshed.disconnect(self.render)
        except Exception:
            pass
        if self.job is not None:
            try:
                self.job.cancelWithoutBlocking()
            except Exception:
                pass
        self.canvas.scene().removeItem(self)


class SwipeTool(QgsMapTool):
    """Cortina: la capa de arriba (la marcada en el panel, o la primera del
    grupo de comparación) se ve solo a la izquierda del cursor."""

    def __init__(self, iface):
        super().__init__(iface.mapCanvas())
        self.iface = iface
        self.item = None
        self.layer = None
        self.setCursor(Qt.SplitHCursor)

    def _pick_layer(self):
        root = QgsProject.instance().layerTreeRoot()
        for group in root.findGroups(True):
            if group.name().startswith('Comparación'):
                layers = [n.layer() for n in group.findLayers()
                          if n.itemVisibilityChecked()]
                if len(layers) >= 2:
                    return layers[0]
        return self.iface.activeLayer()

    def activate(self):
        super().activate()
        layer = self._pick_layer()
        if layer is None:
            self.iface.messageBar().pushInfo(
                'VaquerosGIS', 'Carga antes dos años con "Comparar dos años" '
                'o elige en el panel la capa que quieres pasar.')
            return
        self.layer = layer
        node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
        self._was_visible = node.itemVisibilityChecked() if node else True
        if node:
            node.setItemVisibilityChecked(False)  # el lienzo enseña la de abajo
        self.item = SwipeItem(self.canvas())
        self.item.x = self.canvas().width() / 2
        self.item.set_layer(layer)
        self.iface.messageBar().pushInfo(
            'VaquerosGIS', f'Cortina: a la izquierda, "{layer.name()}". '
            'Mueve el ratón sobre el mapa.')

    def canvasMoveEvent(self, e):
        if self.item is not None:
            self.item.x = e.pos().x()
            self.item.update()

    def deactivate(self):
        if self.item is not None:
            self.item.remove()
            self.item = None
        if self.layer is not None:
            node = QgsProject.instance().layerTreeRoot().findLayer(self.layer.id())
            if node:
                node.setItemVisibilityChecked(self._was_visible)
            self.layer = None
        super().deactivate()
