# Mapas de compromisos de diálogo y población

Mapas del Perú hechos con Python (geopandas, folium, rasterio) sobre dos temas:

- los **compromisos abiertos en espacios de diálogo** que registra la PCM (junio de 2026);
- el **cambio de población 2000–2020 por distrito en Apurímac**, el departamento con más compromisos.

**Tablero:** https://ebeteta-dev.github.io/mapas-Beteta/

## Qué hay en el repositorio

| Archivo | Qué es | Lo genera |
|---|---|---|
| [`index.html`](index.html) | **Tablero.** Una sola página con cuatro cifras clave y cuatro mapas interactivos (OpenStreetMap de fondo, con zoom): puntos de compromisos, mapa de calor, coropleta por departamento y Apurímac con capas de población. | `scripts/tablero.py` |
| [`mapas/mapa1_puntos.html`](mapas/mapa1_puntos.html) | **Mapa 1.** Mapa interactivo con un punto por compromiso (506). Al hacer clic se ven el caso, la región y el tipo (PIP o actividad). | `scripts/mapa1_puntos.py` |
| [`mapas/mapa2_coropleta.png`](mapas/mapa2_coropleta.png) | **Mapa 2.** Número de compromisos por departamento, en 5 clases (cortes naturales de Fisher-Jenks); los departamentos sin compromisos van en gris. 200 ppp. | `scripts/mapa2_coropleta.py` |
| [`mapas/mapa3_raster.png`](mapas/mapa3_raster.png) | **Mapa 3.** Cambio porcentual de población 2000–2020 en los distritos de Apurímac (rojo: pierde; azul: gana). 200 ppp. | `scripts/mapa3_raster.py` |
| [`mapas/indicadores.csv`](mapas/indicadores.csv) | Tabla de los 80 distritos de Apurímac: población 2000 y 2020, cambio porcentual, área y densidad. | `scripts/mapa3_raster.py` |
| [`scripts/descargar_datos.py`](scripts/descargar_datos.py) | Baja las fuentes a `datos/` y descomprime los `.zip`. | — |
| [`requirements.txt`](requirements.txt) | Paquetes de Python con sus versiones exactas. | — |

La carpeta `datos/` no está en el repositorio (ver `.gitignore`): se rehace con `descargar_datos.py`.

### Resultados principales

- **506 compromisos** en **27 casos** y **16 de los 25 departamentos**. Apurímac concentra 141; le siguen Cusco (59), Moquegua (56) y Loreto (55).
- En Apurímac la población estimada pasa de **391 221 a 436 886 (+11,7 %)**, pero **37 de los 80 distritos pierden población**. Los que más crecen son San Jerónimo (+81 %) y Andahuaylas (+68 %); el que más pierde es Huayllati (−34 %).

## Fuentes

Todos los archivos se descargaron el **2 de diciembre de 2026**.

| Fuente | Archivo | Dirección |
|---|---|---|
| PCM, Secretaría de Gestión Social y Diálogo – Compromisos Abiertos en Espacios de Diálogo (junio de 2026), Plataforma Nacional de Datos Abiertos | `compromisos-dialogo_jun2026.csv` | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| GADM 4.1 – límites departamentales (nivel 1) | `gadm41_PER_1.json` | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| GADM 4.1 – límites distritales (nivel 3) | `gadm41_PER_3.json` | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| WorldPop – Global 1 km population, 2000 (personas por celda, sin ajuste ONU) | `per_ppp_2000_1km_Aggregated.tif` | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| WorldPop – Global 1 km population, 2020 (personas por celda, sin ajuste ONU) | `per_ppp_2020_1km_Aggregated.tif` | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |

Mapa de fondo del tablero y del mapa 1: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright).

El CSV de la PCM viene con separador `;` y codificación latin-1. El portal de datos abiertos rechaza clientes que no parecen navegador, así que `descargar_datos.py` envía un User-Agent de navegador.

## Errores encontrados al verificar

### En las coordenadas del CSV de compromisos

| Problema | Filas | Qué se hizo |
|---|---|---|
| La latitud viene escrita como `?-14.8818`: un `?` delante del número, que está en el propio archivo. Por eso la columna LATITUD se lee como texto y no como número. Todas son de Puno (provincia de Melgar: Umachiri, Ayaviri, Cupi, Llalli), IDs 374–431. | 29 | **Corregido:** se quita el `?`. |
| La latitud es positiva (`3.48972`): cae al norte del ecuador, en Colombia, a 393 km del Perú. Son de Tigre (Loreto), IDs 13, 20, 24–33 y 47. | 13 | **Corregido:** se invierte el signo (−3.48972), que cae dentro del distrito de Tigre. |
| Puntos dentro del Perú pero en otra región que la declarada: Asillo (Puno) cae en Áncash, a 798 km de Puno (IDs 387, 390, 399). | 3 | **Sin corregir:** no hay coordenada correcta a la vista. |
| Coporaque (Espinar, Cusco) cae en Arequipa, a 54 km de Cusco (ID 149). | 1 | **Sin corregir.** |
| Atalaya (Ucayali) cae en Junín, a 8,5 km del límite (IDs 60–79). Probablemente es imprecisión. | 20 | **Sin corregir.** |

Las correcciones se aplican al generar los mapas (`mapa1_puntos.py` y `tablero.py`); el CSV en `datos/` queda tal como se descargó. Los mapas de puntos y de calor muestran los 24 puntos sin corregir donde dicen sus coordenadas (por ejemplo, la pequeña mancha del mapa de calor en la costa de Áncash son los 3 de Asillo). La coropleta no se ve afectada, porque cuenta por la región declarada y no por la ubicación del punto.

### En los límites de GADM

- **Lima está partida en dos polígonos:** "Lima" (la región) y "LimaProvince" (Lima Metropolitana). En el CSV ambos son LIMA, así que se fusionan en uno antes de unir (26 polígonos → 25 departamentos). Hoy no hay compromisos en Lima, pero sin esta fusión Lima Metropolitana quedaría fuera.
- **Apurímac tiene 80 distritos en GADM; el INEI reconoce hoy 84.** Los 4 distritos más nuevos siguen incluidos en los distritos de los que se separaron.
- **Los nombres vienen sin espacios** ("SanPedrodeCachora", "MadredeDios"). En `indicadores.csv` se separan ("San Pedro de Cachora"), y se revisaron a mano los 13 nombres de varias palabras.

### En el cálculo de población

- La población de cada distrito es la suma de las celdas de 1 km cuyo centro cae dentro del distrito. Las celdas del borde cuyo centro cae fuera de todos los distritos se pierden: en 2020 la suma de los distritos queda 272 personas por debajo del total del departamento (−0,06 %); en 2000 coinciden.
- Son estimaciones de WorldPop sin ajuste a las cifras de la ONU, así que pueden diferir de los totales del INEI.
- El tablero suma las cifras de `indicadores.csv`, ya redondeadas por distrito, y por eso muestra 391 223 habitantes en 2000; el mapa 3 suma sin redondear y muestra 391 221.

## Cómo rehacerlo

Con Python 3.11, desde la raíz del repositorio (en Windows):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\descargar_datos.py
.\.venv\Scripts\python.exe scripts\mapa1_puntos.py
.\.venv\Scripts\python.exe scripts\mapa2_coropleta.py
.\.venv\Scripts\python.exe scripts\mapa3_raster.py
.\.venv\Scripts\python.exe scripts\tablero.py
```

`mapa3_raster.py` debe correr antes que `tablero.py`, porque crea los rasters recortados de Apurímac y `indicadores.csv`, que el tablero usa.

### Ver los mapas interactivos

Ábrelos en línea ([tablero](https://ebeteta-dev.github.io/mapas-Beteta/), [mapa 1](https://ebeteta-dev.github.io/mapas-Beteta/mapas/mapa1_puntos.html)) o desde un servidor local, **no con doble clic**. OpenStreetMap puede bloquear sus mosaicos (error 403 «Access blocked») a las páginas que no envían la cabecera *Referer*, y un archivo abierto desde la computadora (`file://`) nunca la envía: el mapa de fondo sale lleno de avisos de bloqueo. Pasó al guardar el mapa 1 como PDF desde el archivo local. Los dos HTML muestran un aviso con el enlace en línea cuando se abren así. Para verlos en local:

```powershell
.\.venv\Scripts\python.exe -m http.server 8000
```

y luego abre http://localhost:8000 en el navegador.
