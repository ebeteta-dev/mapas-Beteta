"""Tablero de mapas en un solo archivo: index.html en la raíz del repositorio.

Arma cuatro mapas interactivos con folium (zoom y OpenStreetMap de fondo) y los
pone uno debajo del otro, con un título, cuatro cifras clave y las fuentes:
  1. Puntos de compromisos de diálogo.
  2. Mapa de calor de esos mismos puntos.
  3. Coropleta de compromisos por departamento (dato al pasar el cursor).
  4. Apurímac: grilla de población 2020 y cambio 2000–2020 por distrito, como
     capas que se prenden y apagan.

Cada mapa se incrusta como un iframe con su HTML dentro (srcdoc), así que el
tablero es un único archivo que se abre sin servidor.

Requiere haber corrido antes scripts/descargar_datos.py y scripts/mapa3_raster.py
(este último crea los rasters recortados y mapas/indicadores.csv).

Uso (desde la raíz del proyecto):
    python scripts/tablero.py
"""

import html
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap, MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
SALIDA = RAIZ / "index.html"
REGION = "Apurímac"

AZULES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
GRIS = "#d0d0d0"
COLORES_TIPO = {"PIP": "#1f77b4", "ACTIVIDAD": "#d95f02"}
CLASES_CAMBIO = [  # igual que en mapa3_raster.py
    (-np.inf, -20, "Menos de −20 %", "#b8262b"),
    (-20, -10, "−20 a −10 %", "#e8706b"),
    (-10, -2, "−10 a −2 %", "#f6c3be"),
    (-2, 2, "−2 a 2 %", "#efefef"),
    (2, 10, "2 a 10 %", "#b6d5f8"),
    (10, 20, "10 a 20 %", "#519ced"),
    (20, np.inf, "Más de 20 %", "#1757ac"),
]


def clave(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return "".join(sin_tildes.upper().split())


def miles(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def leyenda(titulo: str, items: list[tuple[str, str]]) -> folium.Element:
    filas = "".join(
        f'<div style="display:flex;align-items:center;gap:6px;margin-top:3px">'
        f'<span style="width:12px;height:12px;border-radius:2px;background:{c};'
        f'border:1px solid #bbb;flex:none"></span>{html.escape(e)}</div>'
        for e, c in items
    )
    return folium.Element(
        '<div style="position:fixed;bottom:48px;left:12px;z-index:9999;background:rgba(255,255,255,.92);'
        'padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.25);'
        '-webkit-print-color-adjust:exact;print-color-adjust:exact;'
        f'font:12px system-ui,sans-serif;color:#222"><b>{html.escape(titulo)}</b>{filas}</div>'
    )


def mapa_base(centro, zoom) -> folium.Map:
    m = folium.Map(location=centro, zoom_start=zoom, tiles=None, control_scale=True,
                   width="100%", height="100%")
    # control=False: el fondo no aparece como opción en el control de capas.
    folium.TileLayer("OpenStreetMap", control=False).add_to(m)
    return m


# --- Datos de compromisos (mismas correcciones que scripts/mapa1_puntos.py) ----
df = pd.read_csv(DATOS / "compromisos-dialogo_jun2026.csv", sep=";", encoding="latin-1")
# 29 latitudes de Puno traen "?" delante; 13 de Tigre (Loreto) el signo invertido.
df["LATITUD"] = pd.to_numeric(df["LATITUD"].astype(str).str.replace(r"[^0-9.\-]", "", regex=True),
                              errors="coerce")
df.loc[df["LATITUD"] > 0, "LATITUD"] *= -1
puntos = df.dropna(subset=["LATITUD", "LONGITUD"])

# --- 1. Puntos ----------------------------------------------------------------
m1 = mapa_base([-9.2, -75.0], 5)
grupo = MarkerCluster(name="Compromisos").add_to(m1)
for _, f in puntos.iterrows():
    folium.CircleMarker(
        [f["LATITUD"], f["LONGITUD"]], radius=6, color=COLORES_TIPO.get(f["TIPO DE COMPROMISO"], "#555"),
        fill=True, fill_opacity=0.8, tooltip=f["TIPO DE COMPROMISO"],
        popup=folium.Popup(f"<b>Caso:</b> {html.escape(f['NOMBRE DEL CASO'])}<br>"
                           f"<b>Región:</b> {html.escape(f['REGIÓN'])}<br>"
                           f"<b>Tipo de compromiso:</b> {html.escape(f['TIPO DE COMPROMISO'])}",
                           max_width=320),
    ).add_to(grupo)
m1.get_root().html.add_child(leyenda("Tipo de compromiso", [(t, c) for t, c in COLORES_TIPO.items()]))

# --- 2. Mapa de calor ------------------------------------------------------------
m2 = mapa_base([-9.2, -75.0], 5)
HeatMap(puntos[["LATITUD", "LONGITUD"]].values.tolist(), name="Concentración",
        radius=18, blur=22, min_opacity=0.35).add_to(m2)

# --- 3. Coropleta por departamento ----------------------------------------------
deptos = gpd.read_file(DATOS / "gadm41_PER_1.json")[["NAME_1", "geometry"]]
deptos["NAME_1"] = deptos["NAME_1"].replace({"LimaProvince": "Lima"})  # ver mapa2_coropleta.py
deptos = deptos.dissolve(by="NAME_1", as_index=False)
deptos["clave"] = deptos["NAME_1"].map(clave)
conteo = df.groupby(df["REGIÓN"].map(clave)).size().rename("compromisos")
deptos = deptos.merge(conteo, left_on="clave", right_index=True, how="left")
assert deptos["compromisos"].sum() == len(df)
# Nombre legible ("MadredeDios" -> "Madre de Dios") tomado del CSV cuando existe.
nombres_csv = df.groupby(df["REGIÓN"].map(clave))["REGIÓN"].first().str.title()
deptos["nombre"] = deptos["clave"].map(nombres_csv).fillna(deptos["NAME_1"])
deptos["dato"] = deptos["compromisos"].map(lambda v: "Sin datos" if pd.isna(v) else f"{int(v)} compromisos")
# Mismos cortes que el PNG (Fisher-Jenks): 2–4, 5–16, 17–30, 31–59, 60–141.
CORTES = [4, 16, 30, 59, np.inf]
ETIQ = ["2–4", "5–16", "17–30", "31–59", "60–141"]


def color_depto(v):
    if pd.isna(v):
        return GRIS
    return AZULES[next(i for i, c in enumerate(CORTES) if v <= c)]


deptos["color"] = deptos["compromisos"].map(color_depto)
deptos["geometry"] = deptos.geometry.simplify(0.01, preserve_topology=True)
m3 = mapa_base([-9.2, -75.0], 5)
folium.GeoJson(
    deptos[["nombre", "dato", "color", "geometry"]].to_json(), name="Compromisos por departamento",
    style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "#ffffff",
                              "weight": 1, "fillOpacity": 0.8},
    highlight_function=lambda f: {"weight": 3, "color": "#222222", "fillOpacity": 0.9},
    tooltip=folium.GeoJsonTooltip(fields=["nombre", "dato"], aliases=["", ""], labels=False,
                                  style="font:13px system-ui,sans-serif"),
).add_to(m3)
m3.get_root().html.add_child(leyenda("N.º de compromisos", list(zip(ETIQ, AZULES)) + [("Sin datos", GRIS)]))

# --- 4. Apurímac: grilla de población y cambio por distrito ----------------------
with rasterio.open(DATOS / "apurimac_ppp_2020_1km.tif") as r:
    pob = r.read(1, masked=True)
    b = r.bounds
# Escala logarítmica: la población por celda va de casi 0 a miles.
norma = mcolors.LogNorm(vmin=1, vmax=float(pob.max()))
cmap = plt.get_cmap("YlOrBr")
rgba = cmap(norma(np.clip(pob.filled(np.nan), 1, None)))
rgba[..., 3] = np.where(pob.mask | (pob.filled(0) < 1), 0, 0.85)  # transparente fuera / sin gente
img = (rgba * 255).astype(np.uint8)

distritos = gpd.read_file(DATOS / "gadm41_PER_3.json").query("NAME_1 == @REGION")
ind = pd.read_csv(RAIZ / "mapas" / "indicadores.csv")
distritos = distritos.merge(ind, left_on="GID_3", right_on="gid_3", validate="1:1")
distritos["color"] = distritos["cambio_pct"].map(
    lambda v: next(c for lo, hi, _, c in CLASES_CAMBIO if lo <= v < hi))
for col in ("pob_2000", "pob_2020"):
    distritos[col + "_txt"] = distritos[col].map(miles)
distritos["cambio_txt"] = distritos["cambio_pct"].map(lambda v: f"{v:+.1f} %")
distritos["dens_txt"] = distritos["densidad_2020"].map(lambda v: f"{v:.1f} hab/km²")
distritos["geometry"] = distritos.geometry.simplify(0.002, preserve_topology=True)

m4 = mapa_base([(b.bottom + b.top) / 2, (b.left + b.right) / 2], 8)
folium.raster_layers.ImageOverlay(
    img, bounds=[[b.bottom, b.left], [b.top, b.right]], name="Población 2020 (grilla 1 km)",
    mercator_project=True,  # el raster está en lat/lon; el mapa, en Web Mercator
).add_to(m4)
folium.GeoJson(
    distritos[["provincia", "distrito", "pob_2000_txt", "pob_2020_txt", "cambio_txt", "dens_txt",
               "color", "geometry"]].to_json(),
    name="Cambio 2000–2020 por distrito",
    # Apagada al inicio: si no, su relleno tapa la grilla. Se prende en el control de capas.
    show=False,
    style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "#555555",
                              "weight": 0.7, "fillOpacity": 0.75},
    highlight_function=lambda f: {"weight": 2.5, "color": "#222222"},
    tooltip=folium.GeoJsonTooltip(
        fields=["distrito", "provincia", "pob_2000_txt", "pob_2020_txt", "cambio_txt", "dens_txt"],
        aliases=["Distrito", "Provincia", "Población 2000", "Población 2020", "Cambio", "Densidad 2020"],
        style="font:12px system-ui,sans-serif"),
).add_to(m4)
folium.LayerControl(collapsed=False).add_to(m4)
m4.get_root().html.add_child(leyenda("Cambio 2000–2020", [(e, c) for _, _, e, c in CLASES_CAMBIO]))
pasos = [1, 10, 100, 1000]
m4.get_root().html.add_child(folium.Element(
    '<div style="position:fixed;bottom:22px;right:12px;z-index:9999;background:rgba(255,255,255,.92);'
    'padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.25);font:12px system-ui,sans-serif;color:#222;'
    'margin-bottom:20px">'
    "<b>Personas por celda (2020)</b>"
    f'<div style="width:160px;height:10px;margin:5px 0 2px;background:linear-gradient(90deg,'
    f'{",".join(mcolors.to_hex(cmap(norma(v))) for v in np.geomspace(1, float(pob.max()), 8))})"></div>'
    f'<div style="display:flex;justify-content:space-between;width:160px">'
    f'{"".join(f"<span>{p:,}</span>".replace(",", " ") for p in pasos)}<span>{miles(pob.max())}</span></div></div>'
))

# --- Cifras clave -------------------------------------------------------------------
pob_reg = {a: ind[f"pob_{a}"].sum() for a in (2000, 2020)}
cambio_reg = (pob_reg[2020] - pob_reg[2000]) / pob_reg[2000] * 100
cifras = [
    (miles(len(df)), "compromisos abiertos en espacios de diálogo"),
    (str(df["NOMBRE DEL CASO"].nunique()), "casos (espacios de diálogo) con compromisos"),
    (f"{int(conteo.size)} de 25", "departamentos con al menos un compromiso"),
    (f"{cambio_reg:+.1f} %".replace(".", ","),
     f"población de {REGION} 2000–2020 ({miles(pob_reg[2000])} → {miles(pob_reg[2020])})"),
]


# --- Página ---------------------------------------------------------------------------
def tarjeta_mapa(n: int, titulo: str, nota: str, m: folium.Map) -> str:
    doc = html.escape(m.get_root().render(), quote=True)
    return (f'<section class="mapa"><h2><span class="n">{n}</span>{html.escape(titulo)}</h2>'
            f'<p class="nota">{nota}</p>'
            f'<iframe title="{html.escape(titulo)}" srcdoc="{doc}" loading="lazy"></iframe></section>')


secciones = [
    tarjeta_mapa(1, "Compromisos de diálogo", f"Un punto por compromiso ({len(puntos)}). Muchos comparten la "
                 "coordenada de su distrito: haz clic en un grupo para abrirlo y en un punto para ver el caso, "
                 "la región y el tipo.", m1),
    tarjeta_mapa(2, "Dónde se concentran", "Mapa de calor de los mismos puntos: más intenso donde hay más "
                 "compromisos cerca.", m2),
    tarjeta_mapa(3, "Compromisos por departamento", "Pasa el cursor sobre un departamento para ver su número "
                 "de compromisos. Conteo según la región declarada en el CSV.", m3),
    tarjeta_mapa(4, f"{REGION}: población y cambio por distrito", "Se abre con la grilla de población "
                 "2020. En el control de capas (arriba a la derecha) prende «Cambio 2000–2020 por distrito» "
                 "y pasa el cursor sobre un distrito para ver sus cifras; apaga la grilla para ver solo el "
                 "cambio.", m4),
]
tarjetas = "".join(f'<div class="cifra"><div class="valor">{html.escape(v)}</div>'
                   f'<div class="etiqueta">{html.escape(e)}</div></div>' for v, e in cifras)

pagina = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mapas de compromisos de diálogo</title>
<style>
  :root {{ --fondo:#f5f6f8; --tarjeta:#ffffff; --texto:#1d1f23; --suave:#5f6670; --borde:#e2e5ea; --acento:#1b64be; }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --fondo:#141518; --tarjeta:#1e2024; --texto:#eceef1; --suave:#a3a9b2; --borde:#30333a; --acento:#6aabf1; }}
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--fondo); color:var(--texto); font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:32px 16px 48px; }}
  h1 {{ font-size:clamp(22px,4vw,30px); margin:0 0 4px; line-height:1.2; }}
  .sub {{ color:var(--suave); margin:0 0 24px; }}
  .cifras {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; margin-bottom:28px; }}
  .cifra {{ background:var(--tarjeta); border:1px solid var(--borde); border-radius:10px; padding:16px; }}
  .valor {{ font-size:30px; font-weight:700; color:var(--acento); line-height:1.1; font-variant-numeric:tabular-nums; }}
  .etiqueta {{ color:var(--suave); font-size:13px; margin-top:6px; }}
  .mapa {{ background:var(--tarjeta); border:1px solid var(--borde); border-radius:10px; padding:16px; margin-bottom:20px; }}
  .mapa h2 {{ font-size:18px; margin:0 0 4px; display:flex; align-items:center; gap:10px; }}
  .n {{ display:inline-grid; place-items:center; width:26px; height:26px; border-radius:50%; background:var(--acento); color:#fff; font-size:14px; flex:none; }}
  .nota {{ color:var(--suave); font-size:14px; margin:0 0 12px; }}
  iframe {{ width:100%; height:560px; border:1px solid var(--borde); border-radius:8px; display:block; background:#ddd; }}
  @media (max-width:600px) {{ iframe {{ height:440px; }} }}
  footer {{ color:var(--suave); font-size:13px; border-top:1px solid var(--borde); padding-top:16px; }}
  footer ul {{ padding-left:18px; margin:8px 0; }}
  a {{ color:var(--acento); }}
  .aviso {{ display:none; background:#fff4d6; color:#222; border:1px solid #d9a400; border-radius:8px; padding:12px 14px; margin-bottom:20px; }}
  .aviso a {{ color:#1b64be; }}
  * {{ -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
</style>
</head>
<body>
<main>
  <h1>Compromisos de diálogo y población</h1>
  <p class="sub">Perú, compromisos abiertos a junio de 2026, y población de {REGION} 2000–2020.</p>
  <div class="aviso" id="aviso-local"><b>¿Los mapas de fondo salen llenos de avisos «Access blocked»?</b>
    OpenStreetMap puede bloquearlos cuando el archivo se abre desde tu computadora. Ábrelo en línea:
    <a href="https://ebeteta-dev.github.io/mapas-Beteta/">https://ebeteta-dev.github.io/mapas-Beteta/</a></div>
  <script>
    // OpenStreetMap puede exigir la cabecera Referer, que una página file:// nunca envía.
    if (location.protocol === "file:") document.getElementById("aviso-local").style.display = "block";
  </script>
  <div class="cifras">{tarjetas}</div>
  {"".join(secciones)}
  <footer>
    <b>Fuentes</b>
    <ul>
      <li>Compromisos: PCM, Secretaría de Gestión Social y Diálogo – <i>Compromisos Abiertos en Espacios de Diálogo</i>
        (junio de 2026), <a href="https://www.datosabiertos.gob.pe">datosabiertos.gob.pe</a>.
        Se corrigieron 29 latitudes de Puno (con un «?» delante) y 13 de Tigre, Loreto (signo invertido).</li>
      <li>Límites departamentales y distritales: <a href="https://gadm.org">GADM 4.1</a>
        (80 distritos en {REGION}; el INEI reconoce hoy 84).</li>
      <li>Población: <a href="https://www.worldpop.org">WorldPop</a>, Global 1 km population 2000 y 2020
        (personas por celda, sin ajuste ONU). Población por distrito = suma de las celdas cuyo centro cae dentro.</li>
      <li>Mapa de fondo: © colaboradores de <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>.</li>
    </ul>
    Generado con <code>scripts/tablero.py</code>.
  </footer>
</main>
</body>
</html>
"""
SALIDA.write_text(pagina, encoding="utf-8")
print(f"Tablero guardado en {SALIDA} ({SALIDA.stat().st_size / 1024:,.0f} KB)")
print("Cifras:", [v for v, _ in cifras])
