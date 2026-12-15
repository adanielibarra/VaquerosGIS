import os

from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProcessingProvider

from .tamaulipas_algorithm import LoadTamaulipasBaseAlgorithm
from .extra_algorithms import (
    CompareYearsAlgorithm,
    CopyToEditAlgorithm,
    SlopeAspectAlgorithm,
)
from .satellite_download import (
    LandsatDownloadAlgorithm,
    Sentinel2DownloadAlgorithm,
)


class TamaulipasBaseProvider(QgsProcessingProvider):

    def loadAlgorithms(self):
        self.addAlgorithm(LoadTamaulipasBaseAlgorithm())
        self.addAlgorithm(Sentinel2DownloadAlgorithm())
        self.addAlgorithm(LandsatDownloadAlgorithm())
        self.addAlgorithm(SlopeAspectAlgorithm())
        self.addAlgorithm(CopyToEditAlgorithm())
        self.addAlgorithm(CompareYearsAlgorithm())

    def id(self):
        return 'vaquerosgis'

    def name(self):
        return 'VaquerosGIS'

    def longName(self):
        return 'VaquerosGIS'

    def icon(self):
        return QIcon(os.path.join(os.path.dirname(__file__), 'icon.png'))
