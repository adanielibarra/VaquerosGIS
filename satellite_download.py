"""
Descarga de imágenes Sentinel-2 y Landsat para Tamaulipas
=========================================================
Busca escenas en el catálogo STAC de Microsoft Planetary Computer
(gratis y sin cuenta), elige la fecha o fechas que cumplen lo pedido
(periodo, nubes, cobertura del área) y descarga solo las bandas marcadas,
recortadas con el estado o con el municipio elegido y apiladas en un
GeoTIFF por fecha, en EPSG:32614.

Solo se lee de cada banda el trozo que cae dentro del área: las imágenes
del catálogo son GeoTIFF optimizados para la nube (COG), y GDAL los lee a
distancia (/vsicurl/) usando sus vistas generales cuando la resolución de
salida es más gruesa que la original.

Valores: se guardan los números digitales originales (UInt16). La escala y
el desplazamiento para pasar a reflectancia se escriben en cada banda del
GeoTIFF (QGIS y GDAL los leen) y en el registro del algoritmo.
"""
import json
import math
import os
import re
import unicodedata

from qgis.PyQt.QtCore import QByteArray, QDate, QDateTime, QTime, QUrl
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.core import (
    QgsBlockingNetworkRequest,
    QgsContrastEnhancement,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsMultiBandColorRenderer,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingLayerPostProcessorInterface,
    QgsProcessingOutputMultipleLayers,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterDateTime,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterNumber,
    QgsProcessingUtils,
    QgsProject,
    QgsRasterBandStats,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)

STAC_URL = 'https://planetarycomputer.microsoft.com/api/stac/v1/search'
SAS_SIGN_ENDPOINT = 'https://planetarycomputer.microsoft.com/api/sas/v1/token/{}'
VSI_PREFIX = '/vsicurl/'  # lectura remota de los COG
DST_CRS = 'EPSG:32614'  # WGS 84 / UTM zona 14N, el SRC de los datos del plugin
STATE_LABEL = 'Estado de Tamaulipas (completo)'
BIG_DOWNLOAD_GB = 2.0

# (clave(s) del recurso en el catálogo, etiqueta, resolución nativa en m,
#  marcada por defecto). Cuando una banda cambia de clave según la misión,
#  se ponen todas las claves posibles.
SENTINEL2 = {
    'collection': 'sentinel-2-l2a',
    'title': 'Sentinel-2 (nivel 2A, reflectancia en superficie)',
    'short': 'S2',
    'bands': [
        (('B01',), 'B01 Aerosoles (443 nm, 60 m)', 60, False),
        (('B02',), 'B02 Azul (490 nm, 10 m)', 10, True),
        (('B03',), 'B03 Verde (560 nm, 10 m)', 10, True),
        (('B04',), 'B04 Rojo (665 nm, 10 m)', 10, True),
        (('B05',), 'B05 Borde rojo 1 (705 nm, 20 m)', 20, True),
        (('B06',), 'B06 Borde rojo 2 (740 nm, 20 m)', 20, True),
        (('B07',), 'B07 Borde rojo 3 (783 nm, 20 m)', 20, True),
        (('B08',), 'B08 Infrarrojo cercano (842 nm, 10 m)', 10, True),
        (('B8A',), 'B8A Infrarrojo cercano estrecho (865 nm, 20 m)', 20, True),
        (('B09',), 'B09 Vapor de agua (945 nm, 60 m)', 60, False),
        (('B11',), 'B11 SWIR 1 (1610 nm, 20 m)', 20, True),
        (('B12',), 'B12 SWIR 2 (2190 nm, 20 m)', 20, True),
    ],
    'rgb': ('B04', 'B03', 'B02'),
    'mask': (('SCL',), 'SCL: clasificación de la escena (nubes, sombras, agua...)', 20),
    'native': 10,
}

LANDSAT = {
    'collection': 'landsat-c2-l2',
    'title': 'Landsat (Colección 2, nivel 2, reflectancia en superficie)',
    'short': 'LS',
    'bands': [
        (('coastal',), 'Costera/aerosoles (443 nm; solo Landsat 8 y 9)', 30, False),
        (('blue',), 'Azul', 30, True),
        (('green',), 'Verde', 30, True),
        (('red',), 'Rojo', 30, True),
        (('nir08',), 'Infrarrojo cercano', 30, True),
        (('swir16',), 'SWIR 1', 30, True),
        (('swir22',), 'SWIR 2', 30, True),
        (('lwir11', 'lwir'), 'Térmica (temperatura de superficie, en K tras la escala)', 30, False),
    ],
    'rgb': ('red', 'green', 'blue'),
    'mask': (('qa_pixel',), 'QA_PIXEL: máscara de calidad (nubes, sombras, nieve...)', 30),
    'native': 30,
    'missions': [('landsat-9', 'Landsat 9 (2021-)', True),
                 ('landsat-8', 'Landsat 8 (2013-)', True),
                 ('landsat-7', 'Landsat 7 (1999-2022; bandas con huecos desde 2003)', False),
                 ('landsat-5', 'Landsat 5 (1984-2013)', False)],
}

RESOLUTIONS = [
    ('Automática (nativa en un municipio, 60 m en el estado completo)', None),
    ('Nativa (la más fina de las bandas elegidas)', 0),
    ('10 m', 10), ('20 m', 20), ('30 m', 30), ('60 m', 60),
    ('100 m', 100), ('250 m', 250),
]

MODES = ['La mejor fecha (la que más área cubre y, a igualdad, con menos nubes)',
         'Todas las fechas que cumplan (un archivo por fecha)']

# Referencias a los posprocesadores: si se destruyen antes de que QGIS
# cargue las capas, no se aplica el estilo.
_POSTPROCESSORS = []


def slug(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Za-z0-9]+', '_', text).strip('_') or 'area'


class RgbStyle(QgsProcessingLayerPostProcessorInterface):
    """Color natural (rojo, verde, azul) con realce por percentiles 2-98."""

    def __init__(self, bands):
        super().__init__()
        self.bands = bands  # índices 1..n de rojo, verde, azul

    def postProcessLayer(self, layer, context, feedback):
        if not isinstance(layer, QgsRasterLayer) or not layer.isValid():
            return
        prov = layer.dataProvider()
        r, g, b = self.bands
        ren = QgsMultiBandColorRenderer(prov, r, g, b)
        for band, setter in ((r, ren.setRedContrastEnhancement),
                             (g, ren.setGreenContrastEnhancement),
                             (b, ren.setBlueContrastEnhancement)):
            ce = QgsContrastEnhancement(prov.dataType(band))
            ce.setContrastEnhancementAlgorithm(
                QgsContrastEnhancement.StretchToMinimumMaximum)
            lo, hi = prov.cumulativeCut(band, 0.02, 0.98, QgsRectangle(), 250000)
            ce.setMinimumValue(lo)
            ce.setMaximumValue(hi)
            setter(ce)
        layer.setRenderer(ren)
        layer.triggerRepaint()


# ---------------------------------------------------------------- red ----

def _http(url, body=None, feedback=None):
    req = QNetworkRequest(QUrl(url))
    req.setHeader(QNetworkRequest.ContentTypeHeader, 'application/json')
    blocking = QgsBlockingNetworkRequest()
    if body is None:
        err = blocking.get(req, forceRefresh=True, feedback=feedback)
    else:
        err = blocking.post(req, QByteArray(json.dumps(body).encode()),
                            forceRefresh=True, feedback=feedback)
    if err != QgsBlockingNetworkRequest.NoError:
        raise QgsProcessingException(
            f'Error de red con {QUrl(url).host()}: {blocking.errorMessage()}')
    return json.loads(bytes(blocking.reply().content()).decode('utf-8'))


def stac_search(collection, bbox, start, end, max_cloud, extra_query,
                feedback, max_pages=20):
    body = {
        'collections': [collection],
        'bbox': bbox,
        'datetime': f'{start}T00:00:00Z/{end}T23:59:59Z',
        'query': dict({'eo:cloud_cover': {'lte': max_cloud}}, **extra_query),
        'limit': 100,
    }
    url, items = STAC_URL, []
    for _ in range(max_pages):
        if feedback.isCanceled():
            break
        page = _http(url, body, feedback)
        items.extend(page.get('features', []))
        nxt = [lk for lk in page.get('links', []) if lk.get('rel') == 'next']
        if not nxt:
            break
        url = nxt[0]['href']
        if nxt[0].get('method', 'GET').upper() == 'POST':
            body = nxt[0].get('body', body) if not nxt[0].get('merge') \
                else dict(body, **nxt[0].get('body', {}))
        else:
            body = None
    return items


def sas_token(collection, feedback):
    return _http(SAS_SIGN_ENDPOINT.format(collection), None, feedback)['token']


def signed(href, token):
    return href + ('&' if '?' in href else '?') + token


def band_scale_offset(item, key, sat):
    """Escala y desplazamiento para pasar el número digital a reflectancia
    (o a kelvin en la banda térmica). Se leen del catálogo (raster:bands);
    si no vienen, se usan los valores publicados por ESA y USGS."""
    rb = item['assets'].get(key, {}).get('raster:bands') or [{}]
    if 'scale' in rb[0]:
        return rb[0].get('scale', 1.0), rb[0].get('offset', 0.0)
    if sat is SENTINEL2:
        base = item['properties'].get('s2:processing_baseline', '0')
        try:
            base = float(base)
        except ValueError:
            base = 0.0
        # Desde la línea de procesado 04.00 (25/01/2022) ESA suma 1000 al
        # número digital (BOA_ADD_OFFSET = -1000).
        return 0.0001, (-0.1 if base >= 4.0 else 0.0)
    if key in ('lwir11', 'lwir'):
        return 0.00341802, 149.0
    return 0.0000275, -0.2


# ---------------------------------------------------------- algoritmo ----

class SatelliteDownloadAlgorithm(QgsProcessingAlgorithm):

    AREA = 'AREA'
    START = 'START'
    END = 'END'
    CLOUD = 'CLOUD'
    COVERAGE = 'COVERAGE'
    BANDS = 'BANDS'
    MASK = 'MASK'
    MISSIONS = 'MISSIONS'
    RESOLUTION = 'RESOLUTION'
    MODE = 'MODE'
    MAX_DATES = 'MAX_DATES'
    ALLOW_BIG = 'ALLOW_BIG'
    OUTPUT = 'OUTPUT'
    OUTPUT_LAYERS = 'OUTPUT_LAYERS'

    SAT = None  # SENTINEL2 o LANDSAT, en las subclases

    def __init__(self):
        super().__init__()
        self._areas = None

    # ---- datos del plugin
    @staticmethod
    def gpkg():
        return os.path.join(os.path.dirname(__file__), 'data',
                            'tamaulipas_base.gpkg')

    def areas(self):
        """[etiqueta del desplegable, ...]: el estado y los municipios en
        orden alfabético."""
        if self._areas is None:
            names = []
            vl = QgsVectorLayer(f'{self.gpkg()}|layername=municipios', 'm', 'ogr')
            if vl.isValid():
                names = sorted({f['name'] for f in vl.getFeatures() if f['name']},
                               key=lambda s: slug(s).lower())
            self._areas = [STATE_LABEL] + names
        return self._areas

    def area_geometry(self, label):
        if label == STATE_LABEL:
            vl = QgsVectorLayer(f'{self.gpkg()}|layername=estado', 'e', 'ogr')
            expr = None
        else:
            vl = QgsVectorLayer(f'{self.gpkg()}|layername=municipios', 'm', 'ogr')
            expr = label
        if not vl.isValid():
            raise QgsProcessingException('No se pudo leer el GeoPackage del plugin.')
        geoms = [QgsGeometry(f.geometry()) for f in vl.getFeatures()
                 if expr is None or f['name'] == expr]
        if not geoms:
            raise QgsProcessingException(f'No encuentro el área "{label}".')
        geom = QgsGeometry.unaryUnion(geoms)
        tr = QgsCoordinateTransform(vl.crs(), QgsCoordinateReferenceSystem(DST_CRS),
                                    QgsProject.instance())
        geom.transform(tr)
        return geom

    # ---- metadatos
    def createInstance(self):
        return self.__class__()

    def group(self):
        return 'Imágenes de satélite'

    def groupId(self):
        return 'satellite'

    def icon(self):
        return QIcon(os.path.join(os.path.dirname(__file__), 'icon.png'))

    def initAlgorithm(self, config=None):
        sat = self.SAT
        self.addParameter(QgsProcessingParameterEnum(
            self.AREA, 'Área', options=self.areas(), defaultValue=0))
        today = QDate.currentDate()
        self.addParameter(QgsProcessingParameterDateTime(
            self.START, 'Desde (fecha)', type=QgsProcessingParameterDateTime.Date,
            defaultValue=QDateTime(today.addDays(-60), QTime(0, 0))))
        self.addParameter(QgsProcessingParameterDateTime(
            self.END, 'Hasta (fecha)', type=QgsProcessingParameterDateTime.Date,
            defaultValue=QDateTime(today, QTime(0, 0))))
        self.addParameter(QgsProcessingParameterNumber(
            self.CLOUD, 'Nubes máximas por escena (%)',
            type=QgsProcessingParameterNumber.Double, minValue=0, maxValue=100,
            defaultValue=20))
        self.addParameter(QgsProcessingParameterNumber(
            self.COVERAGE, 'Cobertura mínima del área (%)',
            type=QgsProcessingParameterNumber.Double, minValue=0, maxValue=100,
            defaultValue=90))
        if 'missions' in sat:
            self.addParameter(QgsProcessingParameterEnum(
                self.MISSIONS, 'Misiones', options=[m[1] for m in sat['missions']],
                allowMultiple=True,
                defaultValue=[i for i, m in enumerate(sat['missions']) if m[2]]))
        self.addParameter(QgsProcessingParameterEnum(
            self.BANDS, 'Bandas a descargar', options=[b[1] for b in sat['bands']],
            allowMultiple=True,
            defaultValue=[i for i, b in enumerate(sat['bands']) if b[3]]))
        self.addParameter(QgsProcessingParameterBoolean(
            self.MASK, 'Descargar también la máscara de nubes, en un archivo '
            f'aparte ({sat["mask"][0][0].upper()})', defaultValue=False))
        self.addParameter(QgsProcessingParameterEnum(
            self.RESOLUTION, 'Resolución de salida', options=[r[0] for r in RESOLUTIONS],
            defaultValue=0))
        self.addParameter(QgsProcessingParameterEnum(
            self.MODE, 'Qué fechas descargar', options=MODES, defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber(
            self.MAX_DATES, 'Máximo de fechas (solo con "Todas las fechas")',
            type=QgsProcessingParameterNumber.Integer, minValue=1, maxValue=100,
            defaultValue=10))
        self.addParameter(QgsProcessingParameterBoolean(
            self.ALLOW_BIG, f'Permitir descargas de más de {BIG_DOWNLOAD_GB:g} GB',
            defaultValue=False))
        self.addParameter(QgsProcessingParameterFolderDestination(
            self.OUTPUT, 'Carpeta de salida'))
        self.addOutput(QgsProcessingOutputMultipleLayers(
            self.OUTPUT_LAYERS, 'Imágenes descargadas'))

    # ---- proceso
    def processAlgorithm(self, parameters, context, feedback):
        from osgeo import gdal, ogr, osr
        gdal.UseExceptions()
        sat = self.SAT

        area_label = self.areas()[self.parameterAsEnum(parameters, self.AREA, context)]
        start = self.parameterAsDateTime(parameters, self.START, context).date()
        end = self.parameterAsDateTime(parameters, self.END, context).date()
        if start > end:
            raise QgsProcessingException('La fecha "Desde" es posterior a "Hasta".')
        max_cloud = self.parameterAsDouble(parameters, self.CLOUD, context)
        min_cov = self.parameterAsDouble(parameters, self.COVERAGE, context)
        band_idx = self.parameterAsEnums(parameters, self.BANDS, context)
        if not band_idx:
            raise QgsProcessingException('Marca al menos una banda.')
        bands = [sat['bands'][i] for i in sorted(band_idx)]
        want_mask = self.parameterAsBoolean(parameters, self.MASK, context)
        res_choice = RESOLUTIONS[self.parameterAsEnum(parameters, self.RESOLUTION, context)][1]
        mode_all = self.parameterAsEnum(parameters, self.MODE, context) == 1
        max_dates = self.parameterAsInt(parameters, self.MAX_DATES, context)
        allow_big = self.parameterAsBoolean(parameters, self.ALLOW_BIG, context)
        out_dir = self.parameterAsString(parameters, self.OUTPUT, context)
        os.makedirs(out_dir, exist_ok=True)

        extra_query = {}
        if 'missions' in sat:
            mis = self.parameterAsEnums(parameters, self.MISSIONS, context)
            if not mis:
                raise QgsProcessingException('Marca al menos una misión.')
            extra_query['platform'] = {'in': [sat['missions'][i][0] for i in mis]}

        # Área en UTM 14N y su caja en grados para la búsqueda.
        aoi = self.area_geometry(area_label)
        aoi_area = aoi.area()
        to_wgs = QgsCoordinateTransform(QgsCoordinateReferenceSystem(DST_CRS),
                                        QgsCoordinateReferenceSystem('EPSG:4326'),
                                        QgsProject.instance())
        from_wgs = QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),
                                          QgsCoordinateReferenceSystem(DST_CRS),
                                          QgsProject.instance())
        bb = to_wgs.transformBoundingBox(aoi.boundingBox())
        bbox = [bb.xMinimum(), bb.yMinimum(), bb.xMaximum(), bb.yMaximum()]

        # Resolución.
        native = min(b[2] for b in bands)
        if res_choice is None:
            res = 60 if area_label == STATE_LABEL else native
        elif res_choice == 0:
            res = native
        else:
            res = res_choice
        if res < native:
            feedback.pushWarning(
                f'Pides {res} m, pero la banda más fina de las elegidas es de '
                f'{native} m: los píxeles se dividen, no se gana detalle.')

        # Búsqueda.
        feedback.pushInfo(f'{sat["title"]}\nÁrea: {area_label}\n'
                          f'Periodo: {start.toString("yyyy-MM-dd")} a '
                          f'{end.toString("yyyy-MM-dd")}; nubes ≤ {max_cloud:g} %')
        feedback.setProgressText('Buscando escenas en Planetary Computer...')
        items = stac_search(sat['collection'], bbox, start.toString('yyyy-MM-dd'),
                            end.toString('yyyy-MM-dd'), max_cloud, extra_query,
                            feedback)
        if feedback.isCanceled():
            return {}
        if not items:
            raise QgsProcessingException(
                'No hay escenas con esas condiciones. Prueba a ampliar las fechas '
                'o a subir el máximo de nubes.')

        # Agrupar por fecha (día UTC de adquisición) y medir cobertura.
        by_date = {}
        for it in items:
            day = it['properties']['datetime'][:10]
            by_date.setdefault(day, []).append(it)
        dates = []
        for day, its in by_date.items():
            geoms = []
            for it in its:
                g = QgsGeometry.fromWkt(
                    ogr.CreateGeometryFromJson(json.dumps(it['geometry'])).ExportToWkt())
                g.transform(from_wgs)
                geoms.append(g)
            cov = QgsGeometry.unaryUnion(geoms).intersection(aoi).area() / aoi_area * 100
            cloud = sum(it['properties'].get('eo:cloud_cover', 0) for it in its) / len(its)
            dates.append((day, cov, cloud, its))
        dates.sort(key=lambda d: d[0])

        feedback.pushInfo('\nFechas encontradas (cobertura del área, nubes medias de las escenas):')
        for day, cov, cloud, its in dates:
            feedback.pushInfo(f'  {day}: {cov:5.1f} %  |  {cloud:4.1f} %  |  {len(its)} escena(s)')

        valid = [d for d in dates if d[1] >= min_cov]
        if not valid:
            best = max(d[1] for d in dates)
            raise QgsProcessingException(
                f'Ninguna fecha cubre al menos el {min_cov:g} % del área (la mejor '
                f'llega al {best:.1f} %). Baja la cobertura mínima o elige un área '
                'más pequeña.')
        if mode_all:
            chosen = valid[-max_dates:] if len(valid) > max_dates else valid
            if len(valid) > max_dates:
                feedback.pushWarning(
                    f'Cumplen {len(valid)} fechas; se descargan las {max_dates} más recientes.')
        else:
            chosen = [sorted(valid, key=lambda d: (-round(d[1], 1), d[2], d[0]))[0]]
            feedback.pushInfo(f'\nFecha elegida: {chosen[0][0]}')

        # Rejilla de salida y tamaño aproximado (sin comprimir).
        ext = aoi.boundingBox()
        xmin = math.floor(ext.xMinimum() / res) * res
        ymin = math.floor(ext.yMinimum() / res) * res
        xmax = math.ceil(ext.xMaximum() / res) * res
        ymax = math.ceil(ext.yMaximum() / res) * res
        npx = (xmax - xmin) / res * (ymax - ymin) / res
        nb = len(bands) + (1 if want_mask else 0)
        size_gb = npx * nb * 2 * len(chosen) / 1024 ** 3
        feedback.pushInfo(f'Resolución: {res} m; tamaño aproximado sin comprimir: '
                          f'{size_gb:.2f} GB ({len(chosen)} fecha(s), {nb} banda(s)).')
        if size_gb > BIG_DOWNLOAD_GB and not allow_big:
            raise QgsProcessingException(
                f'La descarga pesaría unos {size_gb:.1f} GB. Sube la resolución '
                f'(por ejemplo, 60 o 100 m), elige menos bandas o un municipio, o '
                f'marca "Permitir descargas de más de {BIG_DOWNLOAD_GB:g} GB".')

        # Área de recorte en un GeoPackage temporal.
        cut_path = os.path.join(QgsProcessingUtils.tempFolder(), f'aoi_{slug(area_label)}.gpkg')
        drv = ogr.GetDriverByName('GPKG')
        if os.path.exists(cut_path):
            drv.DeleteDataSource(cut_path)
        ds = drv.CreateDataSource(cut_path)
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(32614)
        lyr = ds.CreateLayer('aoi', srs, ogr.wkbMultiPolygon)
        feat = ogr.Feature(lyr.GetLayerDefn())
        feat.SetGeometry(ogr.CreateGeometryFromWkt(aoi.asWkt()))
        lyr.CreateFeature(feat)
        ds = None

        gdal.SetConfigOption('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
        gdal.SetConfigOption('CPL_VSIL_CURL_ALLOWED_EXTENSIONS', '.tif,.TIF')
        gdal.SetConfigOption('GDAL_HTTP_MAX_RETRY', '3')
        gdal.SetConfigOption('GDAL_HTTP_RETRY_DELAY', '2')

        outputs = []
        n_steps = len(chosen) * nb
        step = [0]

        def warp(srcs, dst, band_res, categorical=False):
            # Media al reducir resolución; vecino más próximo al aumentarla
            # (no se inventan valores). Las máscaras son categorías o bits:
            # siempre vecino más próximo, nunca media.
            alg = 'average' if (res > band_res and not categorical) else 'near'

            def cb(pct, msg, data):
                feedback.setProgress((step[0] + pct) / n_steps * 100)
                return 0 if feedback.isCanceled() else 1
            gdal.Warp(dst, srcs, options=gdal.WarpOptions(
                format='GTiff', dstSRS=DST_CRS, xRes=res, yRes=res,
                outputBounds=(xmin, ymin, xmax, ymax), resampleAlg=alg,
                cutlineDSName=cut_path, cutlineLayer='aoi', cropToCutline=False,
                srcNodata=0, dstNodata=0, outputType=gdal.GDT_UInt16,
                multithread=True, warpOptions=['NUM_THREADS=ALL_CPUS'],
                creationOptions=['COMPRESS=DEFLATE', 'TILED=YES', 'BIGTIFF=IF_SAFER'],
                callback=cb))
            step[0] += 1

        for day, cov, cloud, its in chosen:
            if feedback.isCanceled():
                break
            feedback.setProgressText(f'Descargando {day}...')
            token = sas_token(sat['collection'], feedback)
            base = f'{sat["short"]}_{slug(area_label)}_{day}_{res}m'
            tmp_files, descs, scales = [], [], []
            for keys, label, band_res, _ in bands:
                srcs, key_used = [], None
                for it in its:
                    key = next((k for k in keys if k in it['assets']), None)
                    if key:
                        key_used = key_used or key
                        srcs.append(VSI_PREFIX + signed(it['assets'][key]['href'], token))
                if not srcs:
                    feedback.pushWarning(f'{day}: ninguna escena trae "{label}"; se omite.')
                    continue
                tmp = os.path.join(QgsProcessingUtils.tempFolder(), f'{base}_{key_used}.tif')
                feedback.pushInfo(f'  {label}')
                warp(srcs, tmp, band_res)
                if feedback.isCanceled():
                    break
                tmp_files.append(tmp)
                descs.append(label)
                scales.append(band_scale_offset(its[0], key_used, sat))
            if feedback.isCanceled():
                break
            if not tmp_files:
                continue

            # Apilado en un solo GeoTIFF con nombre, escala y desplazamiento
            # en cada banda.
            out = os.path.join(out_dir, base + '.tif')
            vrt = gdal.BuildVRT('', tmp_files, separate=True)
            gdal.Translate(out, vrt, options=gdal.TranslateOptions(
                creationOptions=['COMPRESS=DEFLATE', 'PREDICTOR=2', 'TILED=YES',
                                 'BIGTIFF=IF_SAFER']))
            vrt = None
            ds = gdal.Open(out, gdal.GA_Update)
            for i, (d, (sc, off)) in enumerate(zip(descs, scales), start=1):
                bnd = ds.GetRasterBand(i)
                bnd.SetDescription(d)
                bnd.SetNoDataValue(0)
                bnd.SetScale(sc)
                bnd.SetOffset(off)
            ds.SetMetadata({
                'SATELITE': sat['title'], 'FECHA': day, 'AREA': area_label,
                'COBERTURA_AREA_PCT': f'{cov:.1f}', 'NUBES_ESCENAS_PCT': f'{cloud:.1f}',
                'ESCENAS': ', '.join(it['id'] for it in its),
                'FUENTE': 'Microsoft Planetary Computer (STAC); '
                          + ('Copernicus Sentinel-2, ESA' if sat is SENTINEL2
                             else 'Landsat, USGS'),
            })
            ds = None
            for f in tmp_files:
                try:
                    os.remove(f)
                except OSError:
                    pass
            outputs.append(out)
            feedback.pushInfo(f'Guardado: {out}')
            feedback.pushInfo('  Reflectancia = número digital × escala + desplazamiento:')
            for d, (sc, off) in zip(descs, scales):
                feedback.pushInfo(f'    {d}: × {sc:g} + ({off:g})')
            self._load(context, out, f'{sat["short"]} {day} {area_label}',
                       [b[0][0] for b in bands if b[1] in descs])

            if want_mask:
                keys, label, band_res = sat['mask']
                srcs = [VSI_PREFIX + signed(it['assets'][keys[0]]['href'], token)
                        for it in its if keys[0] in it['assets']]
                if srcs:
                    mout = os.path.join(out_dir, base + f'_{keys[0]}.tif')
                    warp(srcs, mout, band_res, categorical=True)
                    ds = gdal.Open(mout, gdal.GA_Update)
                    ds.GetRasterBand(1).SetDescription(label)
                    ds = None
                    outputs.append(mout)
                    context.addLayerToLoadOnCompletion(mout, QgsProcessingContext.LayerDetails(
                        f'{sat["short"]} {day} {area_label} ({keys[0]})',
                        context.project(), self.OUTPUT_LAYERS))

        return {self.OUTPUT: out_dir, self.OUTPUT_LAYERS: outputs}

    def _load(self, context, path, name, keys):
        details = QgsProcessingContext.LayerDetails(name, context.project(),
                                                    self.OUTPUT_LAYERS)
        rgb = self.SAT['rgb']
        if all(k in keys for k in rgb):
            pp = RgbStyle([keys.index(k) + 1 for k in rgb])
            _POSTPROCESSORS.append(pp)
            details.setPostProcessor(pp)
        context.addLayerToLoadOnCompletion(path, details)

    def _help_common(self):
        return (
            '<p>Busca imágenes en el catálogo de <b>Microsoft Planetary '
            'Computer</b> (gratis, sin cuenta) y descarga <b>solo las bandas '
            'marcadas</b>, recortadas con el <b>área</b> elegida en el '
            'desplegable (el estado completo o un municipio). Se guarda un '
            'GeoTIFF por fecha, en EPSG:32614, y se carga en el proyecto; si '
            'están el rojo, el verde y el azul, en color natural.</p>'
            '<p><b>Cómo elige la fecha.</b> Junta las escenas de un mismo día '
            'y calcula qué parte del área cubren. Descarta los días que no '
            'llegan a la cobertura mínima. Con "La mejor fecha" se queda con '
            'la que más cubre y, si empatan, con la de menos nubes. En el '
            'registro salen todas las fechas encontradas.</p>'
            '<p><b>Ojo con las nubes:</b> el porcentaje es el de la escena '
            'entera, no el de tu área. Una escena con un 5 % de nubes puede '
            'tenerlas todas justo encima de tu municipio. Para eso está la '
            'máscara de nubes.</p>'
            '<p><b>Resolución.</b> En "Automática", un municipio se descarga '
            'a la resolución nativa y el estado completo a 60 m. Al reducir '
            'resolución se promedian los píxeles; al aumentarla (bandas de 20 '
            'o 60 m llevadas a 10 m) se repite el valor, sin inventar nada. '
            f'Si la descarga pasa de {BIG_DOWNLOAD_GB:g} GB, se para y te '
            'avisa.</p>'
            '<p><b>Valores.</b> Se guardan los números digitales originales '
            '(enteros). La escala y el desplazamiento para pasar a '
            'reflectancia van escritos en cada banda y en el registro.</p>'
        )


class Sentinel2DownloadAlgorithm(SatelliteDownloadAlgorithm):
    SAT = SENTINEL2

    def name(self):
        return 'download_sentinel2'

    def displayName(self):
        return 'Descargar Sentinel-2'

    def shortDescription(self):
        return 'Imágenes Sentinel-2 del estado o de un municipio'

    def shortHelpString(self):
        return ('<p><b>Sentinel-2 nivel 2A</b> (reflectancia en superficie, '
                'desde 2017 en el catálogo). Bandas de 10, 20 y 60 m.</p>'
                + self._help_common() +
                '<p>Con líneas de procesado 04.00 o posteriores (desde el '
                '25/01/2022), ESA suma 1000 a los números digitales: el '
                'desplazamiento de −0,1 ya lo tiene en cuenta.</p>'
                '<p style="color:#6b6b6b">Contiene datos modificados de '
                'Copernicus Sentinel.</p>')


class LandsatDownloadAlgorithm(SatelliteDownloadAlgorithm):
    SAT = LANDSAT

    def name(self):
        return 'download_landsat'

    def displayName(self):
        return 'Descargar Landsat'

    def shortDescription(self):
        return 'Imágenes Landsat del estado o de un municipio'

    def shortHelpString(self):
        return ('<p><b>Landsat Colección 2, nivel 2</b> (reflectancia en '
                'superficie), 30 m. Por defecto, Landsat 8 y 9.</p>'
                + self._help_common() +
                '<p>Landsat 7 tiene franjas sin datos desde mayo de 2003 '
                '(fallo del corrector de líneas).</p>'
                '<p style="color:#6b6b6b">Imágenes Landsat por cortesía del '
                'U.S. Geological Survey.</p>')
