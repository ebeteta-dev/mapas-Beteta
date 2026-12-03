"""Coropleta: número de compromisos de diálogo por departamento.

Entrada:  datos/compromisos-dialogo_jun2026.csv  (separador ";", latin-1)
          datos/gadm41_PER_1.json                (límites departamentales)
Salida:   mapas/mapa2_coropleta.png  (200 ppp)

Se cuenta por la columna REGIÓN del CSV (la región declarada de cada
compromiso), no por la ubicación del punto: así los errores de coordenadas
no afectan el conteo.

Uso (desde la raíz del proyecto):
    python scripts/mapa2_coropleta.py
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
import mapclassify
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "compromisos-dialogo_jun2026.csv"
GADM1 = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

# Rampa secuencial de un solo tono (azul), de claro a oscuro: una por clase.
AZULES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
GRIS_SIN_DATOS = "#d0d0d0"
BORDE = "#ffffff"
TEXTO = "#222222"
TEXTO_SUAVE = "#666666"


def clave(texto: str) -> str:
    """Normaliza nombres para unir: 'SAN MARTIN' y 'SanMartín' -> 'SANMARTIN'."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return "".join(sin_tildes.upper().split())


# --- Conteo por departamento ---------------------------------------------------
df = pd.read_csv(CSV, sep=";", encoding="latin-1")
conteo = df.groupby(df["REGIÓN"].map(clave)).size().rename("compromisos")

# --- Unión con los límites -----------------------------------------------------
deptos = gpd.read_file(GADM1)[["NAME_1", "geometry"]]
# GADM parte el departamento de Lima en dos polígonos: "Lima" (Lima región) y
# "LimaProvince" (Lima Metropolitana). En el CSV ambos son "LIMA", así que se
# fusionan en un solo departamento antes de unir: 26 polígonos -> 25.
deptos["NAME_1"] = deptos["NAME_1"].replace({"LimaProvince": "Lima"})
deptos = deptos.dissolve(by="NAME_1", as_index=False)
deptos["clave"] = deptos["NAME_1"].map(clave)
assert deptos["clave"].is_unique, "Hay departamentos repetidos en GADM tras la fusión"
deptos = deptos.merge(conteo, left_on="clave", right_index=True, how="left")

sin_unir = set(conteo.index) - set(deptos["clave"])
if sin_unir:
    raise SystemExit(f"Regiones del CSV que no encontraron departamento en GADM: {sin_unir}")
assert deptos["compromisos"].sum() == len(df), "El total del mapa no coincide con el CSV"

con_datos = deptos[deptos["compromisos"].notna()].copy()
sin_datos = deptos[deptos["compromisos"].isna()]
print(f"Compromisos: {len(df)} en {len(con_datos)} departamentos; "
      f"{len(sin_datos)} polígonos sin datos: {', '.join(sorted(sin_datos['NAME_1']))}")

# --- Clases (cortes naturales de Fisher-Jenks, 5 clases) ----------------------
clases = mapclassify.FisherJenks(con_datos["compromisos"], k=len(AZULES))
con_datos["clase"] = clases.yb
limites_inf = [int(con_datos["compromisos"].min())] + [int(b) + 1 for b in clases.bins[:-1]]
etiquetas = [f"{lo}–{int(hi)}" if lo != int(hi) else f"{lo}"
             for lo, hi in zip(limites_inf, clases.bins)]
print("Clases:", etiquetas, "| departamentos por clase:", list(clases.counts))

# --- Mapa ---------------------------------------------------------------------
# UTM 18S: proyección métrica para que el Perú no se vea deformado.
crs = "EPSG:32718"
con_datos = con_datos.to_crs(crs)
sin_datos = sin_datos.to_crs(crs)

fig, ax = plt.subplots(figsize=(7, 9))
sin_datos.plot(ax=ax, color=GRIS_SIN_DATOS, edgecolor=BORDE, linewidth=0.8)
con_datos.plot(ax=ax, color=[AZULES[c] for c in con_datos["clase"]],
               edgecolor=BORDE, linewidth=0.8)

# Etiqueta con el número en cada departamento con datos.
for _, fila in con_datos.iterrows():
    p = fila.geometry.representative_point()
    oscuro = fila["clase"] >= 2
    ax.annotate(f"{int(fila['compromisos'])}", (p.x, p.y), ha="center", va="center",
                fontsize=8, fontweight="bold", color="white" if oscuro else TEXTO)

ax.set_axis_off()
ax.set_aspect("equal")

leyenda = [Patch(facecolor=c, edgecolor="none", label=e) for c, e in zip(AZULES, etiquetas)]
leyenda.append(Patch(facecolor=GRIS_SIN_DATOS, edgecolor="none", label="Sin datos"))
ax.legend(handles=leyenda, title="N.º de compromisos", loc="lower left",
          frameon=False, fontsize=9, title_fontsize=9, alignment="left")

fig.text(0.06, 0.965, "Compromisos abiertos en espacios de diálogo,\npor departamento",
         ha="left", va="top", fontsize=13, fontweight="bold", color=TEXTO, linespacing=1.2)
fig.text(0.06, 0.905,
         f"Perú, junio de 2026 · {len(df)} compromisos en {len(con_datos)} departamentos",
         ha="left", va="top", fontsize=10, color=TEXTO_SUAVE)
fig.text(0.06, 0.03,
         "Fuente: PCM, Secretaría de Gestión Social y Diálogo – Compromisos Abiertos en Espacios\n"
         "de Diálogo (jun. 2026), datosabiertos.gob.pe. Límites: GADM 4.1. Conteo según la región\n"
         "declarada de cada compromiso. Clases por cortes naturales (Fisher-Jenks).",
         fontsize=7, color=TEXTO_SUAVE, ha="left", va="bottom")

fig.subplots_adjust(left=0.04, right=0.96, top=0.88, bottom=0.10)
SALIDA.parent.mkdir(exist_ok=True)
fig.savefig(SALIDA, dpi=200, facecolor="white")
print(f"Guardado en {SALIDA}")
