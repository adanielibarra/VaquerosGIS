"""
VaquerosGIS: botón, menú y proveedor de Processing.
La carga de capas está en loader.py.
"""
import os

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMenu
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsMapLayerType,
    QgsProject,
)

from .tamaulipas_provider import TamaulipasBaseProvider

# SRC de Tamaulipas: WGS 84 / UTM zona 14N, el mismo de los datos del plugin.
# La zona 14N (de 102 a 96 grados oeste) cubre todo el estado.
TAMAULIPAS_CRS = 'EPSG:32614'

try:
    from qgis.PyQt import sip
except ImportError:  # instalaciones antiguas
    import sip


class TamaulipasBasePlugin:

    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None
        self.extra_actions = []
        self.provider = None
        self.menu = 'VaquerosGIS'
        self.top_menu = None
        self.toolbar = None

    def initProcessing(self):
        provider = TamaulipasBaseProvider()
        if QgsApplication.processingRegistry().addProvider(provider):
            self.provider = provider
        else:
            self.provider = None

    def initGui(self):
        self.initProcessing()
        win = self.iface.mainWindow()
        icon = QIcon(os.path.join(self.plugin_dir, 'icon.png'))
        self.action = QAction(icon, 'Cargar la base de Tamaulipas...', win)
        self.action.setToolTip('VaquerosGIS: cartografía base de proyectos GIS en el estado de Tamaulipas')
        self.action.setStatusTip('Cartografía base de proyectos GIS en el estado de Tamaulipas')
        self.action.triggered.connect(self.run)

        profile_icon = QgsApplication.getThemeIcon('/mActionElevationProfile.svg')
        if profile_icon.isNull():
            profile_icon = icon
        self.profile_action = QAction(profile_icon, 'Perfil topográfico', win)
        self.profile_action.setToolTip('VaquerosGIS: perfil topográfico con el relieve de Tamaulipas')
        self.profile_action.triggered.connect(self.open_profile)

        # Menú propio en la barra de menús de QGIS, antes de Ayuda.
        self.top_menu = QMenu('VaquerosGIS', win)
        self.top_menu.setObjectName('VaquerosGISMenu')
        self.top_menu.addAction(self.action)
        self.top_menu.addSeparator()
        for text, slot in (
                ('Descargar Sentinel-2...',
                 lambda: self.open_algorithm('vaquerosgis:download_sentinel2')),
                ('Descargar Landsat...',
                 lambda: self.open_algorithm('vaquerosgis:download_landsat'))):
            act = QAction(icon, text, win)
            act.triggered.connect(slot)
            self.top_menu.addAction(act)
            self.extra_actions.append(act)
        self.top_menu.addAction(self.profile_action)
        self.top_menu.addSeparator()
        for text, alg in (
                ('Pendientes y orientaciones...', 'vaquerosgis:slope_aspect'),
                ('Copiar capas para editar...', 'vaquerosgis:copy_to_edit'),
                ('Comparar dos años (Sentinel-2 cloudless)...',
                 'vaquerosgis:compare_years')):
            act = QAction(icon, text, win)
            act.triggered.connect(lambda _=False, a=alg: self.open_algorithm(a))
            self.top_menu.addAction(act)
            self.extra_actions.append(act)

        # Herramientas de mapa: ficha del punto y cortina.
        from .map_tools import PointInfoTool, SwipeTool
        canvas = self.iface.mapCanvas()
        info_icon = QgsApplication.getThemeIcon('/mActionIdentify.svg')
        self.info_action = QAction(info_icon, 'Ficha del punto', win)
        self.info_action.setToolTip('VaquerosGIS: clic en el mapa para ver '
                                    'municipio, localidad, altitud y riego')
        self.info_action.setCheckable(True)
        self.info_tool = PointInfoTool(canvas)
        self.info_tool.setAction(self.info_action)
        self.info_action.triggered.connect(
            lambda: canvas.setMapTool(self.info_tool))
        swipe_icon = QgsApplication.getThemeIcon('/mActionSplitFeatures.svg')
        self.swipe_action = QAction(swipe_icon, 'Cortina (comparar capas)', win)
        self.swipe_action.setToolTip('VaquerosGIS: mueve el ratón para '
                                     'comparar dos años o dos capas')
        self.swipe_action.setCheckable(True)
        self.swipe_tool = SwipeTool(self.iface)
        self.swipe_tool.setAction(self.swipe_action)
        self.swipe_action.triggered.connect(
            lambda: canvas.setMapTool(self.swipe_tool))
        self.top_menu.addAction(self.info_action)
        self.top_menu.addAction(self.swipe_action)
        self.top_menu.addSeparator()
        self._add_credits_action(self.top_menu.addAction,
                                 self.top_menu.removeAction)
        win.menuBar().insertMenu(self.iface.helpMenu().menuAction(),
                                 self.top_menu)

        # Barra de herramientas propia: base y perfil, siempre a la vista.
        self.toolbar = self.iface.addToolBar('VaquerosGIS')
        if self.toolbar is not None:
            self.toolbar.setObjectName('VaquerosGISToolbar')
            self.toolbar.addAction(self.action)
            self.toolbar.addAction(self.profile_action)
            self.toolbar.addAction(self.info_action)
            self.toolbar.addAction(self.swipe_action)

        # Al activar el plugin, el proyecto pasa al SRC de Tamaulipas.
        # Se espera a que QGIS termine de arrancar (y de abrir el proyecto,
        # si se abrió uno al lanzar QGIS) antes de tocar nada.
        QTimer.singleShot(0, self.set_tamaulipas_crs)

    def set_tamaulipas_crs(self):
        """Pone el SRC del proyecto en EPSG:32614 si el proyecto no tiene
        capas. Si ya tiene capas, no se toca: el SRC es del usuario."""
        project = QgsProject.instance()
        crs = QgsCoordinateReferenceSystem(TAMAULIPAS_CRS)
        if not crs.isValid() or project.crs() == crs:
            return
        if project.mapLayers():
            self.iface.messageBar().pushMessage(
                'VaquerosGIS',
                f'El proyecto ya tiene capas: no se cambia su SRC '
                f'({project.crs().authid()}). El de Tamaulipas es '
                f'{TAMAULIPAS_CRS} (WGS 84 / UTM zona 14N).',
                level=Qgis.Info, duration=8)
            return
        project.setCrs(crs)
        # Cambiar el SRC de un proyecto vacío no es un cambio del usuario:
        # sin esto, QGIS pregunta al arrancar si se quiere guardar el proyecto.
        project.setDirty(False)

    def open_algorithm(self, alg_id):
        import processing
        try:
            processing.execAlgorithmDialog(alg_id, {})
        except Exception as e:
            self.iface.messageBar().pushMessage(
                'VaquerosGIS', f'No se pudo abrir la herramienta: {e}',
                level=Qgis.Critical, duration=10)

    def open_profile(self):
        """Atajo al perfil de elevación de QGIS (3.26 o posterior), con el
        relieve de Tamaulipas cargado y activado como superficie."""
        if Qgis.QGIS_VERSION_INT < 32600:
            self.iface.messageBar().pushMessage(
                'VaquerosGIS',
                'El perfil topográfico usa la herramienta de perfil de '
                'elevación de QGIS, que llega con la versión 3.26. Tu QGIS es '
                f'la {Qgis.QGIS_VERSION.split("-")[0]}.',
                level=Qgis.Warning, duration=10)
            return
        from .loader import DEM_FILE, dem_color_layer
        dem_path = os.path.normcase(os.path.abspath(
            os.path.join(self.plugin_dir, 'data', DEM_FILE)))
        project = QgsProject.instance()
        dem = None
        for lyr in project.mapLayers().values():
            if (lyr.type() == QgsMapLayerType.RasterLayer
                    and os.path.normcase(os.path.abspath(lyr.source())) == dem_path
                    and lyr.name() == 'Elevación (m)'):
                dem = lyr
                break
        if dem is None:
            dem = dem_color_layer(dem_path)
            if dem is None:
                self.iface.messageBar().pushMessage(
                    'VaquerosGIS', 'No se pudo abrir el relieve del plugin.',
                    level=Qgis.Critical, duration=10)
                return
            project.addMapLayer(dem, False)
            group = project.layerTreeRoot().findGroup('Tamaulipas')
            (group or project.layerTreeRoot()).addLayer(dem)
        props = dem.elevationProperties()
        props.setEnabled(True)
        props.setBandNumber(1)
        props.setZScale(1.0)
        props.setZOffset(0.0)
        dem.triggerRepaint()

        act = self.iface.mainWindow().findChild(QAction, 'mActionElevationProfile')
        if act is not None:
            act.trigger()
            msg = ('Perfil abierto con el relieve de Tamaulipas (unos 90 m de '
                   'píxel). En la barra del panel, pulsa el botón de capturar '
                   'curva y dibuja la línea sobre el mapa: clic izquierdo en '
                   'cada vértice y clic derecho para terminar.')
        else:
            msg = ('Relieve preparado. Abre el perfil desde Ver > Perfil de '
                   'elevación y pulsa el botón de capturar curva.')
        self.iface.messageBar().pushMessage('VaquerosGIS', msg,
                                            level=Qgis.Info, duration=12)

    def unload(self):
        canvas = self.iface.mapCanvas()
        for tool in (getattr(self, 'info_tool', None),
                     getattr(self, 'swipe_tool', None)):
            if tool is not None and canvas.mapTool() is tool:
                canvas.unsetMapTool(tool)
        self.info_tool = self.swipe_tool = None
        self.info_action = self.swipe_action = None
        self._remove_credits_action()
        self.extra_actions = []
        if self.toolbar is not None:
            self.toolbar.deleteLater()
            self.toolbar = None
        if self.top_menu is not None:
            self.iface.mainWindow().menuBar().removeAction(
                self.top_menu.menuAction())
            self.top_menu.deleteLater()
            self.top_menu = None
        self.action = None
        self.profile_action = None
        if self.provider is not None and not sip.isdeleted(self.provider):
            QgsApplication.processingRegistry().removeProvider(self.provider)
        self.provider = None

    def run(self):
        """Abre la ventana del algoritmo, con las casillas para elegir qué
        se carga."""
        import processing
        try:
            processing.execAlgorithmDialog(
                'vaquerosgis:load_tamaulipas_base', {})
        except Exception as e:  # por ejemplo, si el proveedor no se registró
            self.iface.messageBar().pushMessage(
                'VaquerosGIS',
                f'No se pudo abrir la ventana del algoritmo: {e}',
                level=Qgis.Critical, duration=10)

    # ---- credits (film style)
    def _add_credits_action(self, add, remove_name):
        from qgis.PyQt.QtWidgets import QAction
        from .credits import qgis_lang
        self._credits_action = QAction(
            "Créditos" if qgis_lang() == "es" else "Credits",
            self.iface.mainWindow())
        self._credits_action.triggered.connect(self.open_credits)
        add(self._credits_action)
        self._credits_remove = remove_name

    def open_credits(self):
        from .credits import CreditsDialog, INFO
        CreditsDialog(INFO, self.iface.mainWindow()).exec()

    def _remove_credits_action(self):
        a = getattr(self, "_credits_action", None)
        if a is not None:
            self._credits_remove(a)
            self._credits_action = None
