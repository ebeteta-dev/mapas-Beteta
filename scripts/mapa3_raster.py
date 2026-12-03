"""Población por distrito en Apurímac (WorldPop 2000 y 2020).

1. Recorta los rasters de WorldPop (1 km) al departamento de Apurímac.
2. Suma la población de cada distrito (estadística zonal) en 2000 y 2020.
3. Calcula el cambio porcentual 2000–2020 y la densidad (hab/km²).
4. Guarda la tabla en mapas/indicadores.csv y un mapa del cambio en
   mapas/mapa3_raster.png.

Entrada:  datos/per_ppp_{2000,2020}_1km_Aggregated.tif   (WorldPop)
          datos/gadm41_PER_1.json, datos/gadm41_PER_3.json (GADM 4.1)
Salida:   datos/apurimac_ppp_{2000,2020}_1km.tif  (rasters recortados)
          mapas/indicadores.csv
          mapas/mapa3_raster.png  (200 ppp)

Uso (desde la raíz del proyecto):
    python scripts/mapa3_raster.py
"""

import re
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
import rasterio.mask
from matplotlib.patches import Patch
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
MAPAS = RAIZ / "mapas"
DEPARTAMENTO = "Apurímac"
ANIOS = (2000, 2020)

# Proyección de áreas iguales para Sudamérica (Albers): da áreas en m² correctas.
CRS_AREA = "ESRI:102033"
# UTM 18S para dibujar sin deformar.
CRS_MAPA = "EPSG:32718"


def separar_palabras(nombre: str) -> str:
    """GADM junta las palabras: 'SanPedrodeCachora' -> 'San Pedro de Cachora'."""
    # Primero el conector "de"/"del" pegado ('Pedrode' + 'Cachora'). Solo esos:
    # con "la" o "y" se romperían nombres como Micaela o Tumay Huaraca.
    nombre = re.sub(r"(?<=[a-záéíóúñü])(del|de)(?=[A-ZÁÉÍÓÚÑ])", r" \1 ", nombre)
    return re.sub(r"(?<=[a-záéíóúñü])(?=[A-ZÁÉÍÓÚÑ])", " ", nombre)


# --- 1. Recorte de los rasters -------------------------------------------------
depto = gpd.read_file(DATOS / "gadm41_PER_1.json").query("NAME_1 == @DEPARTAMENTO")
distritos = gpd.read_file(DATOS / "gadm41_PER_3.json").query("NAME_1 == @DEPARTAMENTO").copy()
print(f"{DEPARTAMENTO}: {len(distritos)} distritos en {distritos['NAME_2'].nunique()} provincias (GADM 4.1)")

recortes = {}
for anio in ANIOS:
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"apurimac_ppp_{anio}_1km.tif"
    with rasterio.open(origen) as src:
        # all_touched=True conserva las celdas del borde que el límite toca
        # parcialmente; así ningún distrito pierde celdas por el recorte.
        datos, transform = rasterio.mask.mask(src, depto.geometry, crop=True,
                                              all_touched=True, nodata=src.nodata)
        perfil = src.profile | {"height": datos.shape[1], "width": datos.shape[2],
                                "transform": transform, "compress": "deflate"}
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    recortes[anio] = destino
    print(f"Recorte {anio}: {datos.shape[2]}×{datos.shape[1]} celdas -> {destino.name}")

# --- 2. Población por distrito (suma de las celdas cuyo centro cae dentro) ----
for anio in ANIOS:
    zs = zonal_stats(distritos, recortes[anio], stats=["sum", "count"])
    distritos[f"pob_{anio}"] = [z["sum"] for z in zs]
    distritos[f"celdas_{anio}"] = [z["count"] for z in zs]

assert distritos[[f"pob_{a}" for a in ANIOS]].notna().all().all(), "Algún distrito no tiene celdas"

# --- 3. Indicadores ----------------------------------------------------------
distritos["area_km2"] = distritos.to_crs(CRS_AREA).area / 1e6
distritos["cambio_pct"] = (distritos["pob_2020"] - distritos["pob_2000"]) / distritos["pob_2000"] * 100
for anio in ANIOS:
    distritos[f"densidad_{anio}"] = distritos[f"pob_{anio}"] / distritos["area_km2"]

# --- 4. Tabla -----------------------------------------------------------------
tabla = pd.DataFrame({
    "gid_3": distritos["GID_3"],
    "provincia": distritos["NAME_2"].map(separar_palabras),
    "distrito": distritos["NAME_3"].map(separar_palabras),
    "area_km2": distritos["area_km2"].round(1),
    "pob_2000": distritos["pob_2000"].round(0).astype(int),
    "pob_2020": distritos["pob_2020"].round(0).astype(int),
    "cambio_pct": distritos["cambio_pct"].round(1),
    "densidad_2000": distritos["densidad_2000"].round(1),
    "densidad_2020": distritos["densidad_2020"].round(1),
    "celdas_1km": distritos["celdas_2020"],
}).sort_values(["provincia", "distrito"])
MAPAS.mkdir(exist_ok=True)
# utf-8-sig: Excel abre bien las tildes.
tabla.to_csv(MAPAS / "indicadores.csv", index=False, encoding="utf-8-sig")

total = {a: distritos[f"pob_{a}"].sum() for a in ANIOS}
cambio_total = (total[2020] - total[2000]) / total[2000] * 100
print(f"Población {DEPARTAMENTO}: {total[2000]:,.0f} (2000) -> {total[2020]:,.0f} (2020), {cambio_total:+.1f} %")
print(f"Distritos que pierden población: {(distritos['cambio_pct'] < 0).sum()} de {len(distritos)}")
print(f"Tabla guardada en {MAPAS / 'indicadores.csv'}")

# --- 5. Mapa del cambio porcentual ---------------------------------------------
# Escala divergente: rojo = pierde población, azul = gana; gris = casi sin cambio.
CLASES = [  # (mínimo, máximo, etiqueta, color)
    (-np.inf, -20, "Menos de −20 %", "#b8262b"),
    (-20, -10, "−20 a −10 %", "#e8706b"),
    (-10, -2, "−10 a −2 %", "#f6c3be"),
    (-2, 2, "−2 a 2 % (casi sin cambio)", "#efefef"),
    (2, 10, "2 a 10 %", "#b6d5f8"),
    (10, 20, "10 a 20 %", "#519ced"),
    (20, np.inf, "Más de 20 %", "#1757ac"),
]
TEXTO, TEXTO_SUAVE = "#222222", "#666666"


def color_de(valor: float) -> str:
    for lo, hi, _, color in CLASES:
        if lo <= valor < hi:
            return color
    raise ValueError(valor)


d = distritos.to_crs(CRS_MAPA)
provincias = d.dissolve(by="NAME_2", as_index=False)

fig, ax = plt.subplots(figsize=(9, 6.6))
d.plot(ax=ax, color=d["cambio_pct"].map(color_de), edgecolor="white", linewidth=0.5)
provincias.boundary.plot(ax=ax, color="#555555", linewidth=1.1)
for _, fila in provincias.iterrows():
    p = fila.geometry.representative_point()
    ax.annotate(separar_palabras(fila["NAME_2"]).upper(), (p.x, p.y), ha="center", va="center",
                fontsize=7.5, fontweight="bold", color=TEXTO,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75))
ax.set_axis_off()
ax.set_aspect("equal")

conteo = pd.Series([next(e for lo, hi, e, _ in CLASES if lo <= v < hi) for v in d["cambio_pct"]]).value_counts()
leyenda = [Patch(facecolor=c, edgecolor="#bbbbbb" if c == "#efefef" else "none",
                 label=f"{e}  ({conteo.get(e, 0)})") for _, _, e, c in CLASES]
ax.legend(handles=leyenda, title="Cambio de población 2000–2020\n(n.º de distritos)",
          loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False,
          fontsize=8.5, title_fontsize=9, alignment="left")

fig.text(0.04, 0.965, f"Cambio de población por distrito, {DEPARTAMENTO} 2000–2020",
         ha="left", va="top", fontsize=13, fontweight="bold", color=TEXTO)
fig.text(0.04, 0.915,
         f"Población estimada: {total[2000]:,.0f} → {total[2020]:,.0f} ({cambio_total:+.1f} %). "
         f"{(d['cambio_pct'] < 0).sum()} de {len(d)} distritos pierden población.".replace(",", " "),
         ha="left", va="top", fontsize=9.5, color=TEXTO_SUAVE)
fig.text(0.04, 0.025,
         "Fuente: WorldPop, Global 1 km population 2000–2020 (personas por celda, sin ajuste ONU).\n"
         "Límites: GADM 4.1 (80 distritos; el INEI reconoce hoy 84). Población por distrito = suma de las\n"
         "celdas de 1 km cuyo centro cae dentro del distrito. Las líneas gruesas son límites provinciales.",
         fontsize=7, color=TEXTO_SUAVE, ha="left", va="bottom")
fig.subplots_adjust(left=0.02, right=0.68, top=0.86, bottom=0.13)
fig.savefig(MAPAS / "mapa3_raster.png", dpi=200, facecolor="white")
print(f"Mapa guardado en {MAPAS / 'mapa3_raster.png'}")
