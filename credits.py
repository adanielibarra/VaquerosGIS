"""Credits, as the end titles of a film (shared by Daniel Ibarra Marinas'
plugins). Self-contained: only Qt and QGIS settings.

Use:
    from .credits import CreditsTab, CreditsDialog
    tab = CreditsTab(INFO, lang=lambda: "es")      # last tab of a window
    CreditsDialog(INFO, parent).exec()              # plugins without window

INFO = {
    "title": "GLUB",
    "tagline": {"es": "...", "en": "..."},
    "authors": ["Daniel Ibarra Marinas", ...],      # one under another
    "poster": "icon.png",                           # path inside the plugin
    "phrase": {"es": "...", "en": "..."},           # optional
}
The image files are shown as they are, only scaled on screen.
"""

import html
import os

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
                                 QScrollArea, QVBoxLayout, QWidget)

HERE = os.path.dirname(__file__)
PLUGINS_PAGE = "https://plugins.qgis.org/plugins/user/adanielibarra/admin"
PLUGINS_TEXT = "plugins.qgis.org/plugins/user/adanielibarra"

TEXT = {
    "tab": {"es": "Créditos", "en": "Credits"},
    "present": {"es": "UAT Y FIC PRESENTAN", "en": "UAT AND FIC PRESENT"},
    "by": {"es": "BY", "en": "BY"},
    "other": {"es": "OTRAS IDEAS", "en": "OTHER IDEAS"},
}

CSS = """
p { color: #e8e8f0; }
.small { color: #9aa3c0; font-size: 9pt; letter-spacing: 3px; }
.title { color: #ffd83a; font-size: 30pt; font-weight: 700;
         letter-spacing: 6px; }
.role { color: #9aa3c0; font-size: 9pt; letter-spacing: 3px; }
.name { color: #ffffff; font-size: 15pt; font-weight: 600;
        letter-spacing: 2px; }
.syn { color: #9aa3c0; font-size: 9pt; font-style: italic; }
a { color: #ffd83a; text-decoration: none; }
"""


def qgis_lang():
    """'es' if QGIS runs in Spanish, otherwise 'en'."""
    loc = QgsSettings().value("locale/userLocale", "") or ""
    return "es" if str(loc).lower().startswith("es") else "en"


def tr(key, lang):
    return TEXT[key].get(lang, TEXT[key]["en"])


def _pic(path, height):
    lab = QLabel()
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lab.setStyleSheet("background: transparent;")
    pm = QPixmap(path)
    if not pm.isNull():
        lab.setPixmap(pm.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation))
    return lab


class CreditsTab(QWidget):
    def __init__(self, info, lang=None, parent=None):
        super().__init__(parent)
        self.info = info
        self.lang = lang or qgis_lang
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setStyleSheet("QScrollArea, #creditsPage { background: #0b1020; }")
        page = QWidget()
        page.setObjectName("creditsPage")
        v = QVBoxLayout(page)
        v.setContentsMargins(16, 18, 16, 18)
        logos = QHBoxLayout()
        logos.addStretch(1)
        logos.addWidget(_pic(os.path.join(HERE, "credits", "uat.png"), 40))
        logos.addSpacing(18)
        logos.addWidget(_pic(os.path.join(HERE, "credits", "fic.png"), 40))
        logos.addStretch(1)
        v.addLayout(logos)
        self.top = self._text()
        v.addWidget(self.top)
        poster = info.get("poster")
        if poster:
            v.addWidget(_pic(os.path.join(HERE, poster), 200))
        self.body = self._text()
        v.addWidget(self.body)
        v.addStretch(1)
        sc.setWidget(page)
        outer.addWidget(sc)
        self.retranslate()

    @staticmethod
    def _text():
        lab = QLabel()
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        lab.setWordWrap(True)
        lab.setOpenExternalLinks(True)
        lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        lab.setStyleSheet("background: transparent;")
        return lab

    def title(self):
        return tr("tab", self.lang())

    def retranslate(self, *_):
        lg = self.lang()
        e = html.escape
        i = self.info
        self.top.setText('<style>%s</style><p class="small">%s</p>'
                         % (CSS, e(tr("present", lg))))
        names = "".join('<p class="name">%s</p>' % e(a.upper())
                        for a in i["authors"])
        phrase = (i.get("phrase") or {}).get(lg) or \
            (i.get("phrase") or {}).get("en")
        self.body.setText(
            '<style>%s</style>'
            '<p class="title">%s</p>'
            '<p class="small">%s</p>'
            '<p>&nbsp;</p>'
            '<p class="role">%s</p>%s'
            '<p>&nbsp;</p>'
            '<p class="role">%s</p>'
            '<p><a href="%s">%s</a></p>'
            '%s' % (
                CSS, e(i["title"].upper()),
                e(i["tagline"].get(lg, i["tagline"]["en"])),
                e(tr("by", lg)), names, e(tr("other", lg)),
                PLUGINS_PAGE, PLUGINS_TEXT,
                ('<p>&nbsp;</p><p class="syn">%s</p>' % e(phrase))
                if phrase else ""))

    def html(self):
        return self.top.text() + self.body.text()


class CreditsDialog(QDialog):
    """For plugins that only live in the Processing toolbox."""

    def __init__(self, info, parent=None, lang=None):
        super().__init__(parent)
        self.tab = CreditsTab(info, lang, self)
        self.setWindowTitle("%s · %s" % (info["title"], self.tab.title()))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.tab)
        self.resize(560, 760)


INFO = {'title': 'VaquerosGIS', 'poster': 'icon.png', 'authors': ['Daniel Ibarra Marinas', 'Ana Mónica García'], 'tagline': {'es': 'LA BASE CARTOGRÁFICA DE TAMAULIPAS', 'en': 'THE BASE MAP OF TAMAULIPAS'}, 'phrase': {'es': '¡Va-que-roooos!', 'en': '¡Va-que-roooos!'}}
