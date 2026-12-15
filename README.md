# VaquerosGIS

**Cartografía base de proyectos GIS en el estado de Tamaulipas.**

Plugin de QGIS con una base cartográfica de Tamaulipas (México) lista para
trabajar.

Desarrollado en la **Facultad de Ingeniería y Ciencias (FIC)** de la
**Universidad Autónoma de Tamaulipas (UAT)** por **Daniel Ibarra Marinas**
y **Ana Mónica de Jhesú García**.

## Para qué sirve

Para empezar un proyecto en Tamaulipas sin perder tiempo buscando,
recortando y dando estilo a las capas de referencia. Añade al proyecto
actual un grupo "Tamaulipas" con todo preparado.

## Al activar el plugin

Nada más activarlo (o al arrancar QGIS con el plugin activo), el proyecto
pasa al SRC de Tamaulipas: **WGS 84 / UTM zona 14N (EPSG:32614)**, el mismo
de los datos del plugin. Solo se hace si el proyecto no tiene capas; si ya
tiene, se deja su SRC y sale un aviso.

## Cómo se usa

Se abre desde tres sitios, y los tres llevan a la misma ventana:

- **Caja de herramientas de Processing:** VaquerosGIS →
  Cartografía base → VaquerosGIS.
- **Barra de herramientas VaquerosGIS** (propia): botón con el logo de la
  FIC. Al lado, el botón del perfil topográfico.
- **Menú VaquerosGIS**, en la barra de menús de QGIS (antes de Ayuda) →
  Cargar la base de Tamaulipas.

En la ventana hay cinco casillas. Todas vienen marcadas salvo la de relieve:

- **Imagen de satélite (Sentinel-2 cloudless 2018, EOX).** 10 m de píxel;
  gratis solo para uso no comercial.
- **Relieve:** modelo digital de elevaciones con sombreado. Viene
  desmarcada porque, dentro del estado, tapa la imagen de satélite.
- **Polígonos:** estado, municipios (con su nombre) y localidades (áreas).
- **Distritos de riego:** los 7 de Tamaulipas.
- **Puntos:** localidades, colonias y campus.

Marca lo que quieras y pulsa Ejecutar. Solo se añade lo marcado, siempre
en el mismo orden: puntos arriba, polígonos en medio, relieve debajo e
imagen al fondo.

## Módulos

### Descargar Sentinel-2 y Descargar Landsat

Menú VaquerosGIS, o Caja de herramientas → VaquerosGIS →
Imágenes de satélite. Busca imágenes en el catálogo STAC de **Microsoft
Planetary Computer** (gratis y sin cuenta) y descarga solo lo que pides:

- **Área:** desplegable con el estado completo o cualquiera de los 43
  municipios. La imagen sale recortada con ese límite.
- **Fechas** (desde, hasta) y **nubes máximas por escena** (%).
- **Cobertura mínima del área** (%): se descartan los días cuyas escenas no
  cubren esa parte del área.
- **Bandas:** se eligen con casillas. Sentinel-2: B01 a B12 y B8A (por
  defecto, las diez de 10 y 20 m). Landsat: costera, azul, verde, rojo,
  infrarrojo cercano, SWIR 1, SWIR 2 y térmica (por defecto, de azul a
  SWIR 2). En Landsat se eligen también las misiones (por defecto, 8 y 9).
- **Máscara de nubes** opcional, en un archivo aparte (SCL en Sentinel-2,
  QA_PIXEL en Landsat).
- **Resolución:** automática (nativa en un municipio, 60 m en el estado
  completo), nativa, o 10, 20, 30, 60, 100 o 250 m. Al reducir resolución
  se promedian los píxeles; al aumentarla se repite el valor. La máscara
  siempre con vecino más próximo.
- **Qué fechas:** la mejor (la que más área cubre y, si empatan, la de menos
  nubes) o todas las que cumplan, con un máximo.

Se guarda un GeoTIFF por fecha en EPSG:32614, con las bandas apiladas y su
nombre, y se carga en el proyecto (en color natural si están rojo, verde y
azul). Se guardan los **números digitales originales**; la escala y el
desplazamiento para pasar a reflectancia van en cada banda y en el
registro. Si la descarga pasa de 2 GB, se para y avisa.

**Ojo:** el porcentaje de nubes es el de la escena entera, no el de tu
área. Para saber si tu zona está despejada, descarga la máscara.

### Perfil topográfico

Menú VaquerosGIS → Perfil topográfico, o el botón del perfil en la barra
VaquerosGIS. Es un atajo a la
herramienta de perfil de elevación de QGIS (hace falta QGIS 3.26 o
posterior): carga el relieve de Tamaulipas si no está, lo activa como
superficie y abre el panel del perfil. Dibujas la línea con el botón de
capturar curva y sale el perfil. El relieve tiene unos 90 m de píxel: vale
para perfiles regionales, no para detalle.

### Pendientes y orientaciones

Menú VaquerosGIS → Pendientes y orientaciones. Calcula, con el relieve del
plugin, la **pendiente en %** (clases 0-2, 2-5, 5-10, 10-15, 15-30, 30-60 y
más de 60 %) y la **orientación** en 8 sectores, para todo el estado o para
un municipio. Guarda los GeoTIFF en la carpeta que elijas y los carga con
estilo. Con 90 m de píxel las pendientes salen suavizadas: sirve para ver el
conjunto, no para una parcela.

### Copiar capas para editar

Las capas del plugin se cargan en solo lectura. Esta herramienta copia las
que elijas a un GeoPackage tuyo y las cambia en el proyecto por la copia,
en el mismo sitio y con el mismo estilo y etiquetas. La copia ya se puede
editar.

### Comparar dos años y cortina

Menú VaquerosGIS → Comparar dos años. Carga dos años del mosaico
Sentinel-2 cloudless de EOX (de 2018 a 2024). Luego pulsa el botón de la
**cortina** en la barra VaquerosGIS y mueve el ratón sobre el mapa: a la
izquierda del cursor se ve el año de antes y a la derecha, el de después.
La cortina vale también para dos capas cualesquiera: elige en el panel la
de arriba y pulsa el botón.

### Ficha del punto

Botón de la ficha en la barra VaquerosGIS: haces clic en el mapa y te dice
el municipio, la altitud, si estás dentro de una localidad (o cuál es la
más cercana), si es distrito de riego y las coordenadas (UTM 14N y
geográficas).

## Qué añade

Con todas las casillas marcadas, las capas se añaden en este orden:

| Posición | Capa | Elementos | Estilo |
|---|---|---|---|
| Arriba | Campus (puntos) | 1 | Magenta, 0,5 mm |
| | Colonias (puntos) | 87 | Cian, 0,5 mm |
| | Localidades (puntos) | 8.004 | Rojo, 0,5 mm |
| En medio | Estado (polígono) | 1 | Contorno blanco, sin relleno |
| | Municipios (polígonos) | 43 | Contorno amarillo, sin relleno. Nombres en cursiva de 8 pt, del mismo amarillo, con un halo negro fino |
| | Localidades (áreas) | 63 | Contorno verde, sin relleno |
| | Distritos de riego | 7 | Azul celeste, trama rayada a 45° y contorno del mismo color |
| Debajo | Sombreado | | Multidireccional, mezclado por multiplicación (opacidad 55 %) |
| | Elevación (m) | | Tintas hipsométricas suaves, de verde a ocre y blanco |
| Abajo | Sentinel-2 cloudless 2018 (EOX) | | Imagen de fondo |

Todas las capas están recortadas con el límite del estado y se cargan en
**solo lectura**, para no modificar por error los datos del plugin. Si el
proyecto está vacío, el SRC pasa a WGS 84 / UTM zona 14N (EPSG:32614), que
cubre todo el estado, y el mapa se encuadra en Tamaulipas. Si el proyecto
ya tiene capas, no se toca su SRC.

### Distritos de riego

Son los 7 distritos de riego de Tamaulipas según CONAGUA. Traen, entre
otros, estos campos del año agrícola 2016-2017: `id_dr` (clave), `nom_dr`
(nombre), `num_usu` (usuarios), `sup_tot` (superficie total), `sup_rasup`,
`sup_rasub` y `sup_rtot` (superficie regada con agua superficial,
subterránea y total), y `vol_asup`, `vol_asub` y `vol_atot` (volúmenes de
agua). Las unidades no vienen en la fuente; por las cifras, las superficies
parecen hectáreas (sin confirmar con CONAGUA). Los nombres se
dejan tal como vienen en la fuente (por ejemplo, "Xicotencatl" y "Animas",
sin tilde).

Se cargan **con su geometría oficial, sin recortar**. Casi todos caen
enteros dentro del estado; la excepción es el 050 Acuña Falcón, con solo el
65 % dentro.

**Ojo con las superficies.** El área del polígono no coincide con el campo
`sup_tot` de la propia fuente:

| Distrito | Área del polígono (ha) | `sup_tot` | Dentro de Tamaulipas |
|---|---|---|---|
| 002 Mante | 20.194 | 16.767 | 100 % |
| 025 Bajo Río Bravo | 255.163 | 201.431 | 99,9 % |
| 026 Bajo Río San Juan | 85.416 | 75.901 | 100 % |
| 029 Xicoténcatl | 27.997 | 23.673 | 100 % |
| 050 Acuña Falcón | 31.601 | 14.036 | 65 % |
| 086 Soto la Marina | 42.754 | 35.925 | 100 % |
| 092A Río Pánuco, Unidad Ánimas | 56.835 | 41.526 | 100 % |

El polígono marca el perímetro del distrito, que probablemente incluye
superficie sin derecho a riego (poblaciones, caminos, canales). Para
superficies, usa los atributos, no el área del polígono.

### Relieve

Modelo digital de elevaciones (MDE) de Tamaulipas, ya recortado con el
estado:

| Dato | Valor |
|---|---|
| Fuente | sin determinar |
| SRC | EPSG:32614 |
| Resolución | 84 × 92 m (píxeles no cuadrados, habitual al reproyectar un MDE de 3 segundos de arco) |
| Alturas | de −15 a 3.503 m; la mitad del estado está por debajo de 133 m |
| Archivo | GeoTIFF en teselas, comprimido sin pérdida (DEFLATE), con pirámides, 7,6 MB |

Se carga en dos capas del mismo archivo: **Elevación (m)**, con tintas
hipsométricas suaves, y **Sombreado**, un sombreado multidireccional que
se mezcla por multiplicación sobre los colores. Ambas se suavizan con
remuestreo bilineal. Colores, opacidad y exageración vertical están al
principio de `loader.py`.

Avisos:

- Hay un 4 % de píxeles bajo 0 m, sobre todo en la costa y la Laguna
  Madre. Es normal en estos modelos y no son necesariamente errores, pero
  no son profundidades.
- A esta resolución, y con los errores verticales habituales de varios
  metros, el MDE sirve como base general del estado, **no para estudios
  costeros** de playas o dunas.

Al ver el estado entero, QGIS puede ocultar algunos nombres
de municipios para que no se pisen; al acercarse aparecen.

## Datos

- **Who's On First** (https://whosonfirst.org). Es obligatorio enlazar a su
  licencia: https://whosonfirst.org/docs/licenses/. Algunas de sus fuentes
  exigen atribución (por ejemplo, GeoNames y Quattroshapes, CC-BY).
- **Procesado:** todas las capas se recortaron con el límite de Tamaulipas
  de Who's On First. En los polígonos se eliminaron los fragmentos de
  municipios o localidades vecinas con menos del 1 % de su superficie
  dentro del estado (astillas del recorte). SRC: EPSG:32614.
- **Relieve:** fuente del modelo digital de elevaciones sin determinar.
  Recortado con el estado y comprimido sin pérdida.
- **Distritos de riego:** Comisión Nacional del Agua (CONAGUA), a través
  del servicio INFOTECA de SEMARNAT
  (`geomatica.semarnat.gob.mx/arcgis/rest/services/INFOTECA/Agua`, capa
  "Distritos de Riego"), año agrícola 2016-2017. Descargado en WGS 84 y
  reproyectado a EPSG:32614.
- **Imagen de fondo:** Sentinel-2 cloudless - https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2017 & 2018).
  Licencia CC BY-NC-SA 4.0: solo uso no comercial. La atribución es
  obligatoria y tiene que verse junto al mapa.

## Estado

Versión estable. Si encuentras un error, abre un
[issue](https://github.com/adanielibarra/VaquerosGIS/issues).

## Cambios

- **0.3.0:** seis estilos a elegir para las capas vectoriales; la imagen de fondo pasa de Google (sus condiciones no permiten este uso) a Sentinel-2 cloudless 2018 de EOX; herramientas nuevas: pendientes y orientaciones, copiar capas para editar, comparar dos años de Sentinel-2 cloudless con cortina y ficha del punto.
- **0.2.1:** corrige un falso positivo del escáner de seguridad de
  plugins.qgis.org; sin cambios en el funcionamiento.
- **0.2.0:** deja de ser experimental. Módulos nuevos: descarga de Sentinel-2 y Landsat (estado o
  municipio, fechas, nubes, bandas y resolución a elegir) y atajo al perfil
  topográfico de QGIS con el relieve de Tamaulipas.
- **0.1.4:** al activar el plugin, el proyecto pasa a EPSG:32614 (WGS 84 /
  UTM zona 14N) si no tiene capas.
- **0.1.1:** relieve (modelo digital de elevaciones con sombreado), en
  su propia casilla; los 7 distritos de riego de Tamaulipas (CONAGUA), en azul
  celeste con trama rayada y con su propia casilla;
  nombres de los municipios a 8 pt.
- **0.1.0:** primera versión.

## Licencia

Código: GPL v3. Ver [LICENSE](LICENSE). Datos: ver la sección Datos.
