"""
Temas de estilo de las capas vectoriales de VaquerosGIS.

Cada tema define, para cada capa, una lista de "capas de símbolo" que se
dibujan una encima de otra (la primera, abajo). Con eso se consiguen halos,
dobles líneas y brillos sin efectos de pintura, que van en cualquier QGIS
desde la 3.16.

Formato:
  línea   -> (color, opacidad 0-1, grosor mm, estilo 'solid'|'dash'|'dot'|'dash dot')
  punto   -> (forma, tamaño mm, color, opacidad, color de borde o None, grosor de borde mm)
  relleno -> (color, opacidad) o None
  trama   -> (color, opacidad, grosor mm, separación mm, ángulo) o None
"""
from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (
    QgsFillSymbol,
    QgsLinePatternFillSymbolLayer,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsSimpleFillSymbolLayer,
    QgsSimpleLineSymbolLayer,
    QgsSimpleMarkerSymbolLayer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayerSimpleLabeling,
)

THEMES = {
    # 1 -------------------------------------------------------------------
    'fic': {
        'name': 'Institucional FIC-UAT (satélite y relieve)',
        'campus_punto': [('circle', 4.4, '#d97706', 0.35, None, 0),
                         ('star', 3.4, '#f59e0b', 1, '#ffffff', 0.3)],
        'colonias_punto': [('circle', 1.4, '#f59e0b', 1, '#3a2400', 0.2)],
        'localidades_punto': [('circle', 0.65, '#ffffff', 0.9, '#14532d', 0.1)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#0f3d1c', 0.55, 2.2, 'solid'),
                             ('#ffffff', 1, 0.7, 'solid')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#000000', 0.35, 0.9, 'solid'),
                                 ('#f59e0b', 1, 0.35, 'dash')]},
        'localidades_poligono': {'fill': ('#2e8a3d', 0.30), 'hatch': None,
                                 'lines': [('#7ee08f', 1, 0.3, 'solid')]},
        'distritos_riego': {'fill': ('#1e88e5', 0.15),
                            'hatch': ('#64b5f6', 0.9, 0.25, 2.0, 45),
                            'lines': [('#0d47a1', 0.5, 1.0, 'solid'),
                                      ('#90caf9', 1, 0.4, 'solid')]},
        'labels': {'color': '#fde68a', 'size': 8, 'italic': True,
                   'bold': False, 'family': None,
                   'buffer': '#1f2937', 'buffer_alpha': 0.85,
                   'buffer_size': 0.6},
    },
    # 2 -------------------------------------------------------------------
    'nitido': {
        'name': 'Satélite nítido (alto contraste, para el satélite)',
        'campus_punto': [('circle', 4.2, '#000000', 0.45, None, 0),
                         ('star', 3.4, '#ff4fa3', 1, '#ffffff', 0.35)],
        'colonias_punto': [('circle', 1.6, '#22d3ee', 1, '#000000', 0.25)],
        'localidades_punto': [('circle', 0.7, '#ff6b5e', 1, '#000000', 0.1)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#000000', 0.5, 2.4, 'solid'),
                             ('#ffffff', 1, 0.9, 'solid')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#000000', 0.45, 1.0, 'solid'),
                                 ('#ffe14d', 1, 0.4, 'solid')]},
        'localidades_poligono': {'fill': None, 'hatch': None,
                                 'lines': [('#000000', 0.4, 0.8, 'solid'),
                                           ('#a7f3d0', 1, 0.35, 'solid')]},
        'distritos_riego': {'fill': ('#22d3ee', 0.12),
                            'hatch': ('#22d3ee', 0.8, 0.25, 2.0, 45),
                            'lines': [('#000000', 0.4, 1.0, 'solid'),
                                      ('#22d3ee', 1, 0.45, 'solid')]},
        'labels': {'color': '#ffe14d', 'size': 8, 'italic': True,
                   'bold': True, 'family': None,
                   'buffer': '#000000', 'buffer_alpha': 0.9,
                   'buffer_size': 0.7},
    },
    # 3 -------------------------------------------------------------------
    'atlas': {
        'name': 'Atlas clásico (sobrio, para el relieve)',
        'campus_punto': [('square', 2.6, '#b22222', 1, '#ffffff', 0.4)],
        'colonias_punto': [('circle', 1.4, '#ffffff', 1, '#333333', 0.3)],
        'localidades_punto': [('circle', 0.55, '#222222', 0.9, None, 0)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#8b5a2b', 0.35, 3.0, 'solid'),
                             ('#3d2b1f', 1, 0.55, 'dash dot')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#5b5b5b', 0.9, 0.3, 'dash')]},
        'localidades_poligono': {'fill': ('#b5523b', 0.35), 'hatch': None,
                                 'lines': [('#7a2e1f', 1, 0.25, 'solid')]},
        'distritos_riego': {'fill': ('#5b8fb9', 0.18),
                            'hatch': ('#2b5d8a', 0.8, 0.2, 1.4, 45),
                            'lines': [('#2b5d8a', 1, 0.4, 'solid')]},
        'labels': {'color': '#3d2b1f', 'size': 8, 'italic': True,
                   'bold': False, 'family': 'Georgia',
                   'buffer': '#ffffff', 'buffer_alpha': 0.75,
                   'buffer_size': 0.6},
    },
    # 4 -------------------------------------------------------------------
    'neon': {
        'name': 'Nocturno neón (vistoso, para el satélite)',
        'campus_punto': [('circle', 5.0, '#ffd166', 0.25, None, 0),
                         ('circle', 3.2, '#ffd166', 0.45, None, 0),
                         ('star', 2.8, '#ffd166', 1, '#ffffff', 0.2)],
        'colonias_punto': [('circle', 2.2, '#00e5ff', 0.3, None, 0),
                           ('circle', 1.1, '#a5f3ff', 1, None, 0)],
        'localidades_punto': [('circle', 0.6, '#ff8cc6', 0.85, None, 0)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#00e5ff', 0.25, 3.0, 'solid'),
                             ('#00e5ff', 0.5, 1.4, 'solid'),
                             ('#e0fbff', 1, 0.5, 'solid')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#b388ff', 0.3, 1.2, 'solid'),
                                 ('#d1b3ff', 1, 0.3, 'solid')]},
        'localidades_poligono': {'fill': ('#ff4fa3', 0.18), 'hatch': None,
                                 'lines': [('#ff8cc6', 1, 0.3, 'solid')]},
        'distritos_riego': {'fill': ('#00e5ff', 0.10),
                            'hatch': ('#00e5ff', 0.6, 0.2, 1.8, 45),
                            'lines': [('#00e5ff', 0.35, 1.2, 'solid'),
                                      ('#a5f3ff', 1, 0.35, 'solid')]},
        'labels': {'color': '#e2d1ff', 'size': 8, 'italic': True,
                   'bold': False, 'family': None,
                   'buffer': '#0b1020', 'buffer_alpha': 0.9,
                   'buffer_size': 0.6},
    },
    # 5 -------------------------------------------------------------------
    'pastel': {
        'name': 'Minimal pastel (limpio, para el satélite)',
        'campus_punto': [('diamond', 3.2, '#e76f51', 1, '#ffffff', 0.4)],
        'colonias_punto': [('circle', 1.3, '#e9c46a', 1, '#ffffff', 0.2)],
        'localidades_punto': [('circle', 0.55, '#ffffff', 0.7, None, 0)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#ffffff', 0.9, 1.0, 'solid')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#ffffff', 0.55, 0.25, 'solid')]},
        'localidades_poligono': {'fill': ('#f4a261', 0.35), 'hatch': None,
                                 'lines': [('#f4a261', 1, 0.2, 'solid')]},
        'distritos_riego': {'fill': ('#8ecae6', 0.35), 'hatch': None,
                            'lines': [('#8ecae6', 1, 0.3, 'solid')]},
        'labels': {'color': '#ffffff', 'size': 8, 'italic': False,
                   'bold': False, 'family': None,
                   'buffer': '#264653', 'buffer_alpha': 0.7,
                   'buffer_size': 0.5},
    },
    # Estilo de la versión 0.2.3, por si alguien lo echa de menos ----------
    'original': {
        'name': 'Original (versión 0.2.3)',
        'campus_punto': [('circle', 0.5, '#ff00ff', 1, None, 0)],
        'colonias_punto': [('circle', 0.5, '#00e5ff', 1, None, 0)],
        'localidades_punto': [('circle', 0.5, '#ff3b30', 1, None, 0)],
        'estado': {'fill': None, 'hatch': None,
                   'lines': [('#ffffff', 1, 0.8, 'solid')]},
        'municipios': {'fill': None, 'hatch': None,
                       'lines': [('#ffd60a', 1, 0.4, 'solid')]},
        'localidades_poligono': {'fill': None, 'hatch': None,
                                 'lines': [('#7cfc00', 1, 0.3, 'solid')]},
        'distritos_riego': {'fill': None,
                            'hatch': ('#4fc3f7', 1, 0.3, 1.5, 45),
                            'lines': [('#4fc3f7', 1, 0.6, 'solid')]},
        'labels': {'color': '#ffd60a', 'size': 8, 'italic': True,
                   'bold': False, 'family': None,
                   'buffer': '#000000', 'buffer_alpha': 1,
                   'buffer_size': 0.4},
    },
}

# Orden del desplegable (el primero es el de por defecto).
THEME_KEYS = ['fic', 'nitido', 'atlas', 'neon', 'pastel', 'original']
DEFAULT_THEME = THEME_KEYS[0]


def theme(key):
    return THEMES.get(key, THEMES[DEFAULT_THEME])


def _rgba(color, alpha):
    c = QColor(color)
    c.setAlphaF(alpha)
    return f'{c.red()},{c.green()},{c.blue()},{c.alpha()}'


def _line_layer(spec):
    color, alpha, width, style = spec
    return QgsSimpleLineSymbolLayer.create({
        'line_color': _rgba(color, alpha), 'line_width': str(width),
        'line_width_unit': 'MM', 'line_style': style,
        'joinstyle': 'round', 'capstyle': 'round'})


def marker_symbol(specs):
    symbol = QgsMarkerSymbol()
    symbol.deleteSymbolLayer(0)
    for shape, size, color, alpha, ocolor, owidth in specs:
        props = {'name': shape, 'color': _rgba(color, alpha),
                 'size': str(size), 'size_unit': 'MM'}
        if ocolor:
            props.update({'outline_color': ocolor,
                          'outline_width': str(owidth),
                          'outline_width_unit': 'MM'})
        else:
            props['outline_style'] = 'no'
        symbol.appendSymbolLayer(QgsSimpleMarkerSymbolLayer.create(props))
    return symbol


def fill_symbol(spec):
    symbol = QgsFillSymbol()
    symbol.deleteSymbolLayer(0)
    if spec.get('fill'):
        color, alpha = spec['fill']
        symbol.appendSymbolLayer(QgsSimpleFillSymbolLayer.create({
            'color': _rgba(color, alpha), 'style': 'solid',
            'outline_style': 'no'}))
    if spec.get('hatch'):
        color, alpha, width, dist, angle = spec['hatch']
        hatch = QgsLinePatternFillSymbolLayer()
        hatch.setLineAngle(angle)
        hatch.setDistance(dist)
        hatch.setDistanceUnit(QgsUnitTypes.RenderMillimeters)
        hatch.setLineWidth(width)
        hatch.setLineWidthUnit(QgsUnitTypes.RenderMillimeters)
        c = QColor(color)
        c.setAlphaF(alpha)
        hatch.setColor(c)
        line = hatch.subSymbol()
        if line is not None:
            line.setColor(c)
            line.setWidth(width)
        symbol.appendSymbolLayer(hatch)
    for spec_line in spec.get('lines', []):
        symbol.appendSymbolLayer(_line_layer(spec_line))
    return symbol


def layer_symbol(key, layer_name):
    """Símbolo de una capa del GeoPackage según el tema."""
    t = theme(key)
    spec = t[layer_name]
    if layer_name.endswith('_punto'):
        return marker_symbol(spec)
    return fill_symbol(spec)


def municipality_labels(key, field='name'):
    lab = theme(key)['labels']
    font = QFont()
    if lab.get('family'):
        font.setFamily(lab['family'])
    font.setItalic(lab['italic'])
    font.setBold(lab['bold'])
    fmt = QgsTextFormat()
    fmt.setFont(font)
    fmt.setSize(lab['size'])
    fmt.setSizeUnit(QgsUnitTypes.RenderPoints)
    fmt.setColor(QColor(lab['color']))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(lab['buffer_size'])
    buf.setSizeUnit(QgsUnitTypes.RenderMillimeters)
    buf.setColor(QColor(lab['buffer']))
    buf.setOpacity(lab['buffer_alpha'])
    fmt.setBuffer(buf)
    settings = QgsPalLayerSettings()
    settings.fieldName = field
    settings.setFormat(fmt)
    return QgsVectorLayerSimpleLabeling(settings)
