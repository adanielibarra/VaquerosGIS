"""
Herramientas extra de VaquerosGIS (Processing):
  - Pendientes y orientaciones del relieve, del estado o de un municipio.
  - Copiar capas para editar: pasa capas de solo lectura a un GeoPackage
    propio y las cambia en el proyecto, con su estilo.
  - Comparar dos años de Sentinel-2 cloudless (EOX).
"""
import os

from osgeo import gdal
from qgis.PyQt.QtGui import QColor, QIcon
from qgis.core import (
    QgsColorRampShader,
    QgsCoordinateTransformContext,
    QgsGeometry,
    QgsPalettedRasterRenderer,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterMultipleLayers,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

try:
    from qgis.core import Qgis
    NO_THREADING = Qgis.ProcessingAlgorithmFlag.NoThreading
except AttributeError:
    NO_THREADING = QgsProcessingAlgorithm.FlagNoThreading

PLUGIN_DIR = os.path.dirname(__file__)
GPKG = os.path.join(PLUGIN_DIR, 'data', 'tamaulipas_base.gpkg')
DEM = os.path.join(PLUGIN_DIR, 'data', 'tamaulipas_dem.tif')
STATE_LABEL = 'Todo el estado'

# Clases de pendiente en %, las habituales en agronomía y conservación de
# suelos (de llano a muy escarpado).
SLOPE_CLASSES = [
    (2, '#1a9850', '0 a 2 % (llano)'),
    (5, '#91cf60', '2 a 5 % (suave)'),
    (10, '#d9ef8b', '5 a 10 % (moderada)'),
    (15, '#fee08b', '10 a 15 % (fuerte)'),
    (30, '#fc8d59', '15 a 30 % (muy fuerte)'),
    (60, '#d73027', '30 a 60 % (escarpada)'),
    (100000, '#7f0000', 'Más de 60 % (muy escarpada)'),
]
# Orientación en 8 sectores. GDAL da 0 = norte, en sentido horario.
ASPECT_CLASSES = [
    (1, '#e41a1c', 'Norte'), (2, '#ff7f00', 'Noreste'),
    (3, '#ffd92f', 'Este'), (4, '#a6d854', 'Sureste'),
    (5, '#1b9e77', 'Sur'), (6, '#377eb8', 'Suroeste'),
    (7, '#7570b3', 'Oeste'), (8, '#e7298a', 'Noroeste'),
]
# Años disponibles de Sentinel-2 cloudless en maps.eox.at (2018 en adelante).
EOX_YEARS = ['2018', '2019', '2020', '2021', '2022', '2023', '2024']
EOX_LICENSE_NOTE = ('Sentinel-2 cloudless: CC BY-NC-SA 4.0, gratis solo para '
                    'uso no comercial.')


def eox_layer(year):
    uri = ('type=xyz&url=https://tiles.maps.eox.at/wmts/1.0.0/'
           f's2cloudless-{year}_3857/default/g/%7Bz%7D/%7By%7D/%7Bx%7D.jpg'
           '&zmax=14&zmin=0')
    lyr = QgsRasterLayer(uri, f'Sentinel-2 cloudless {year} (EOX)', 'wms')
    prev = int(year) - 1
    lyr.setAttribution(
        'Sentinel-2 cloudless - https://s2maps.eu by EOX IT Services GmbH '
        f'(Contains modified Copernicus Sentinel data {prev} & {year})')
    lyr.setAttributionUrl('https://s2maps.eu')
    return lyr


def municipality_names():
    vl = QgsVectorLayer(f'{GPKG}|layername=municipios', 'm', 'ogr')
    if not vl.isValid():
        return []
    return sorted({f['name'] for f in vl.getFeatures() if f['name']})


def area_geometry(label):
    """Geometría (en el SRC de los datos, EPSG:32614) del estado o de un
    municipio."""
    if label == STATE_LABEL:
        vl = QgsVectorLayer(f'{GPKG}|layername=estado', 'e', 'ogr')
        feats = list(vl.getFeatures())
    else:
        vl = QgsVectorLayer(f'{GPKG}|layername=municipios', 'm', 'ogr')
        feats = [f for f in vl.getFeatures() if f['name'] == label]
    if not feats:
        raise QgsProcessingException(f'No encuentro el área "{label}".')
    return QgsGeometry.unaryUnion([QgsGeometry(f.geometry()) for f in feats])


def _discrete_renderer(layer, classes):
    ramp = QgsColorRampShader()
    try:
        ramp.setColorRampType(QgsColorRampShader.Discrete)
    except AttributeError:
        ramp.setColorRampType(Qgis.ShaderInterpolationMethod.Discrete)
    ramp.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(v, QColor(c), lab)
        for v, c, lab in classes])
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    layer.setRenderer(renderer)


def _paletted_renderer(layer, classes):
    items = [QgsPalettedRasterRenderer.Class(v, QColor(c), lab)
             for v, c, lab in classes]
    layer.setRenderer(QgsPalettedRasterRenderer(layer.dataProvider(), 1, items))


def _group(name):
    root = QgsProject.instance().layerTreeRoot()
    parent = root.findGroup('Tamaulipas') or root
    return parent.findGroup(name) or parent.insertGroup(0, name)


class _Base(QgsProcessingAlgorithm):
    def createInstance(self):
        return self.__class__()

    def group(self):
        return 'Herramientas'

    def groupId(self):
        return 'tools'

    def icon(self):
        return QIcon(os.path.join(PLUGIN_DIR, 'icon.png'))

    def flags(self):
        return super().flags() | NO_THREADING


# ---------------------------------------------------------------------------
class SlopeAspectAlgorithm(_Base):
    AREA = 'AREA'
    OUTPUT = 'OUTPUT'

    def __init__(self):
        super().__init__()
        self._areas = None

    def areas(self):
        if self._areas is None:
            self._areas = [STATE_LABEL] + municipality_names()
        return self._areas

    def name(self):
        return 'slope_aspect'

    def displayName(self):
        return 'Pendientes y orientaciones'

    def shortHelpString(self):
        return (
            '<p>Calcula la <b>pendiente</b> (en %) y la <b>orientación</b> '
            '(8 sectores) a partir del relieve del plugin, para todo el estado '
            'o para un municipio, y las carga con estilo.</p>'
            '<p>Clases de pendiente: 0-2, 2-5, 5-10, 10-15, 15-30, 30-60 y '
            'más de 60 %.</p>'
            '<p><b>Ojo:</b> el relieve tiene unos 90 m de píxel, así que las '
            'pendientes salen suavizadas: los taludes y las laderas cortas '
            'quedan por debajo de su valor real. Vale para ver el conjunto, no '
            'para una parcela. Las zonas llanas no tienen orientación y salen '
            'transparentes.</p>')

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterEnum(
            self.AREA, 'Zona', options=self.areas(), defaultValue=0))
        self.addParameter(QgsProcessingParameterFolderDestination(
            self.OUTPUT, 'Carpeta donde guardar los GeoTIFF'))

    def processAlgorithm(self, parameters, context, feedback):
        label = self.areas()[self.parameterAsEnum(parameters, self.AREA, context)]
        out_dir = self.parameterAsString(parameters, self.OUTPUT, context)
        os.makedirs(out_dir, exist_ok=True)
        if not os.path.exists(DEM):
            raise QgsProcessingException('No encuentro el relieve del plugin.')
        geom = area_geometry(label)
        tag = 'estado' if label == STATE_LABEL else ''.join(
            c for c in label if c.isalnum() or c in ' -').strip().replace(' ', '_')

        feedback.pushInfo(f'Recortando el relieve: {label}...')
        cut = f'/vsimem/vaq_cut_{id(self)}.geojson'
        gdal.FileFromMemBuffer(cut, (
            '{"type":"FeatureCollection","crs":{"type":"name","properties":'
            '{"name":"urn:ogc:def:crs:EPSG::32614"}},"features":[{"type":'
            f'"Feature","properties":{{}},"geometry":{geom.asJson()}}}]}}'))
        dem_clip = os.path.join(out_dir, f'relieve_{tag}.tif')
        gdal.Warp(dem_clip, DEM, cutlineDSName=cut, cropToCutline=True,
                  dstNodata=-9999, creationOptions=['COMPRESS=DEFLATE'])
        gdal.Unlink(cut)
        feedback.setProgress(30)

        slope = os.path.join(out_dir, f'pendiente_{tag}.tif')
        aspect_raw = f'/vsimem/vaq_aspect_{id(self)}.tif'
        aspect = os.path.join(out_dir, f'orientacion_{tag}.tif')
        feedback.pushInfo('Calculando la pendiente...')
        gdal.DEMProcessing(slope, dem_clip, 'slope', slopeFormat='percent',
                           computeEdges=True, creationOptions=['COMPRESS=DEFLATE'])
        feedback.setProgress(60)
        feedback.pushInfo('Calculando la orientación...')
        gdal.DEMProcessing(aspect_raw, dem_clip, 'aspect', computeEdges=True)
        # Orientación en 8 sectores de 45 grados, con el norte centrado
        # en 0 (de 337,5 a 22,5). Llano (-9999) queda sin datos (0).
        self._sectors(aspect_raw, aspect)
        gdal.Unlink(aspect_raw)
        feedback.setProgress(90)

        g = _group('Pendientes y orientaciones')
        for path, name, classes, paletted in (
                (aspect, f'Orientación: {label}', ASPECT_CLASSES, True),
                (slope, f'Pendiente (%): {label}', SLOPE_CLASSES, False)):
            lyr = QgsRasterLayer(path, name, 'gdal')
            if not lyr.isValid():
                feedback.pushWarning(f'No se pudo cargar {path}')
                continue
            if paletted:
                _paletted_renderer(lyr, classes)
            else:
                _discrete_renderer(lyr, classes)
            QgsProject.instance().addMapLayer(lyr, False)
            g.insertLayer(0, lyr)
        feedback.setProgress(100)
        return {self.OUTPUT: out_dir}

    @staticmethod
    def _sectors(src, dst):
        """Orientación en grados -> 8 sectores (1 = norte ... 8 = noroeste).
        Lo llano (sin orientación) queda como sin datos (0)."""
        import numpy as np
        ds = gdal.Open(src)
        a = ds.GetRasterBand(1).ReadAsArray().astype('float32')
        sec = np.zeros(a.shape, dtype='uint8')
        valid = a >= 0
        sec[valid] = (((a[valid] + 22.5) % 360) // 45).astype('uint8') + 1
        out = gdal.GetDriverByName('GTiff').Create(
            dst, ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte,
            ['COMPRESS=DEFLATE'])
        out.SetGeoTransform(ds.GetGeoTransform())
        out.SetProjection(ds.GetProjection())
        band = out.GetRasterBand(1)
        band.WriteArray(sec)
        band.SetNoDataValue(0)
        out = None
        ds = None


# ---------------------------------------------------------------------------
class CopyToEditAlgorithm(_Base):
    LAYERS = 'LAYERS'
    OUTPUT = 'OUTPUT'

    def name(self):
        return 'copy_to_edit'

    def displayName(self):
        return 'Copiar capas para editar'

    def shortHelpString(self):
        return (
            '<p>Las capas del plugin se cargan en solo lectura para no '
            'estropear sus datos. Esta herramienta copia las capas que elijas '
            'a un <b>GeoPackage tuyo</b> y las cambia en el proyecto por la '
            'copia, en el mismo sitio del panel de capas y con el mismo estilo '
            'y etiquetas. La copia ya se puede editar.</p>'
            '<p>Si el GeoPackage ya existe, se le añaden las capas (una capa '
            'con el mismo nombre se sobrescribe).</p>')

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterMultipleLayers(
            self.LAYERS, 'Capas que quieres editar',
            layerType=QgsProcessing.TypeVectorAnyGeometry))
        self.addParameter(QgsProcessingParameterFileDestination(
            self.OUTPUT, 'GeoPackage de destino',
            fileFilter='GeoPackage (*.gpkg)'))

    def processAlgorithm(self, parameters, context, feedback):
        layers = self.parameterAsLayerList(parameters, self.LAYERS, context)
        dest = self.parameterAsFileOutput(parameters, self.OUTPUT, context)
        if not layers:
            raise QgsProcessingException('No has elegido ninguna capa.')
        if not dest.lower().endswith('.gpkg'):
            dest += '.gpkg'
        project = QgsProject.instance()
        root = project.layerTreeRoot()
        used = set()
        for i, lyr in enumerate(layers):
            if feedback.isCanceled():
                break
            base = ''.join(c if c.isalnum() else '_' for c in lyr.name()).strip('_')
            name = base.lower() or 'capa'
            n = 2
            while name in used:
                name = f'{base.lower()}_{n}'
                n += 1
            used.add(name)
            opts = QgsVectorFileWriter.SaveVectorOptions()
            opts.driverName = 'GPKG'
            opts.layerName = name
            opts.actionOnExistingFile = (
                QgsVectorFileWriter.CreateOrOverwriteLayer
                if os.path.exists(dest) else QgsVectorFileWriter.CreateOrOverwriteFile)
            tctx = project.transformContext() or QgsCoordinateTransformContext()
            if hasattr(QgsVectorFileWriter, 'writeAsVectorFormatV3'):
                res = QgsVectorFileWriter.writeAsVectorFormatV3(lyr, dest, tctx, opts)
            else:
                res = QgsVectorFileWriter.writeAsVectorFormatV2(lyr, dest, tctx, opts)
            if res[0] != QgsVectorFileWriter.NoError:
                feedback.pushWarning(f'No se pudo copiar "{lyr.name()}": {res[1]}')
                continue
            new = QgsVectorLayer(f'{dest}|layername={name}', lyr.name(), 'ogr')
            if not new.isValid():
                feedback.pushWarning(f'No se pudo abrir la copia de "{lyr.name()}".')
                continue
            new.setRenderer(lyr.renderer().clone())
            if lyr.labeling() is not None:
                new.setLabeling(lyr.labeling().clone())
            new.setLabelsEnabled(lyr.labelsEnabled())
            new.setAttribution(lyr.attribution())
            new.setOpacity(lyr.opacity())
            node = root.findLayer(lyr.id())
            project.addMapLayer(new, False)
            if node is not None:
                parent = node.parent()
                idx = parent.children().index(node)
                new_node = parent.insertLayer(idx, new)
                new_node.setItemVisibilityChecked(node.itemVisibilityChecked())
                project.removeMapLayer(lyr.id())
            else:
                root.insertLayer(0, new)
            feedback.pushInfo(f'"{new.name()}" ya se puede editar ({dest}).')
            feedback.setProgress(100 * (i + 1) / len(layers))
        return {self.OUTPUT: dest}


# ---------------------------------------------------------------------------
class CompareYearsAlgorithm(_Base):
    YEAR_A = 'YEAR_A'
    YEAR_B = 'YEAR_B'

    def name(self):
        return 'compare_years'

    def displayName(self):
        return 'Comparar dos años (Sentinel-2 cloudless)'

    def shortHelpString(self):
        return (
            '<p>Carga dos años del mosaico Sentinel-2 cloudless de EOX '
            '(10 m, sin nubes) para comparar cambios: ciudades que crecen, '
            'cultivos nuevos, presas, costa...</p>'
            '<p>Después, pulsa el botón de la <b>cortina</b> en la barra de '
            'VaquerosGIS y mueve el ratón sobre el mapa: a la izquierda del '
            'cursor se ve el año de arriba y a la derecha, el de abajo.</p>'
            f'<p style="color:#6b6b6b">{EOX_LICENSE_NOTE}</p>')

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterEnum(
            self.YEAR_A, 'Año de antes', options=EOX_YEARS, defaultValue=0))
        self.addParameter(QgsProcessingParameterEnum(
            self.YEAR_B, 'Año de después', options=EOX_YEARS,
            defaultValue=len(EOX_YEARS) - 1))

    def processAlgorithm(self, parameters, context, feedback):
        a = EOX_YEARS[self.parameterAsEnum(parameters, self.YEAR_A, context)]
        b = EOX_YEARS[self.parameterAsEnum(parameters, self.YEAR_B, context)]
        if a == b:
            raise QgsProcessingException('Elige dos años distintos.')
        g = _group(f'Comparación {a}-{b}')
        # El de antes arriba: la cortina lo enseña a la izquierda del cursor.
        for year in (b, a):
            lyr = eox_layer(year)
            if not lyr.isValid():
                feedback.pushWarning(f'No se pudo cargar el año {year}.')
                continue
            QgsProject.instance().addMapLayer(lyr, False)
            g.insertLayer(0, lyr)
        feedback.pushInfo('Pulsa el botón de la cortina y mueve el ratón '
                          'sobre el mapa.')
        return {}
