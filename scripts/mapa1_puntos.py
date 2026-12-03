"""Mapa interactivo de compromisos de diálogo (PCM): un punto por compromiso.

Entrada:  datos/compromisos-dialogo_jun2026.csv  (separador ";", latin-1)
          datos/gadm41_PER_1.json                (para validar coordenadas)
Salida:   mapas/mapa1_puntos.html

Uso (desde la raíz del proyecto):
    python scripts/mapa1_puntos.py
"""

import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "compromisos-dialogo_jun2026.csv"
GADM1 = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

COLORES = {"PIP": "#1f77b4", "ACTIVIDAD": "#d95f02"}


def normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes ni espacios: 'Madre de Dios' -> 'MADREDEDIOS'."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return "".join(sin_tildes.upper().split())


df = pd.read_csv(CSV, sep=";", encoding="latin-1")
print(f"Filas en el CSV: {len(df)}")

# --- Limpieza de coordenadas -------------------------------------------------
# 1) 29 filas de Puno traen la latitud como "?-14.8818": un carácter suelto
#    delante del número. Se quita todo lo que no sea dígito, signo o punto.
df["LATITUD"] = pd.to_numeric(
    df["LATITUD"].astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce"
)
# 2) Todo el Perú está al sur del ecuador salvo una franja mínima de Loreto
#    (latitud máx. ~ -0.04). Las filas de Tigre (Loreto) traen 3.48972, que cae
#    en Colombia: es un signo perdido. Se invierte el signo de latitudes > 0.
positivas = df["LATITUD"] > 0
print(f"Latitudes con signo invertido corregidas: {positivas.sum()}")
df.loc[positivas, "LATITUD"] = -df.loc[positivas, "LATITUD"]

sin_coord = df["LATITUD"].isna() | df["LONGITUD"].isna()
print(f"Filas sin coordenadas utilizables: {sin_coord.sum()}")
puntos = df[~sin_coord].copy()

# --- Validación: ¿cada punto cae dentro de la región que dice el CSV? --------
gdf = gpd.GeoDataFrame(
    puntos, geometry=gpd.points_from_xy(puntos["LONGITUD"], puntos["LATITUD"]), crs="EPSG:4326"
)
regiones = gpd.read_file(GADM1)[["NAME_1", "geometry"]]
cruce = gpd.sjoin(gdf, regiones, how="left", predicate="within")
cruce = cruce[~cruce.index.duplicated()]
coincide = cruce["REGIÓN"].map(normalizar) == cruce["NAME_1"].map(normalizar)
# GADM separa "Lima Province" (Lima Metropolitana) de "Lima" (región).
coincide |= (cruce["REGIÓN"].map(normalizar) == "LIMA") & cruce["NAME_1"].map(normalizar).str.startswith("LIMA")
print(f"Puntos dentro de su región según GADM: {coincide.sum()} de {len(cruce)}")
if not coincide.all():
    print(cruce.loc[~coincide, ["ID", "REGIÓN", "NAME_1", "LONGITUD", "LATITUD"]].to_string())

# --- Mapa ---------------------------------------------------------------------
mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
# Muchos compromisos comparten la misma coordenada (la del distrito), así que
# se agrupan: al hacer clic en un grupo los puntos se abren en abanico y cada
# uno muestra su popup.
grupo = MarkerCluster(name="Compromisos", options={"spiderfyOnMaxZoom": True}).add_to(mapa)

for _, fila in puntos.iterrows():
    tipo = fila["TIPO DE COMPROMISO"]
    popup = folium.Popup(
        f"<b>Caso:</b> {fila['NOMBRE DEL CASO']}<br>"
        f"<b>Región:</b> {fila['REGIÓN']}<br>"
        f"<b>Tipo de compromiso:</b> {tipo}",
        max_width=350,
    )
    folium.CircleMarker(
        location=[fila["LATITUD"], fila["LONGITUD"]],
        radius=6,
        color=COLORES.get(tipo, "#555555"),
        fill=True,
        fill_opacity=0.8,
        popup=popup,
        tooltip=tipo,
    ).add_to(grupo)

leyenda = "".join(
    f'<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
    f'background:{c};margin-right:6px"></span>{t}</div>'
    for t, c in COLORES.items()
)
mapa.get_root().html.add_child(folium.Element(
    '<div style="position:fixed;bottom:24px;left:24px;z-index:9999;background:white;'
    'padding:8px 10px;border:1px solid #999;border-radius:4px;font:13px sans-serif">'
    f"<b>Tipo de compromiso</b>{leyenda}</div>"
))

SALIDA.parent.mkdir(exist_ok=True)
mapa.save(SALIDA)
print(f"Puntos en el mapa: {len(puntos)}")
print(f"Coordenadas distintas: {puntos.groupby(['LONGITUD', 'LATITUD']).ngroups}")
print(f"Guardado en {SALIDA}")
