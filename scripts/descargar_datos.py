"""Descarga los datos del proyecto a la carpeta datos/ y descomprime los .zip.

Uso (desde la raíz del proyecto):
    python scripts/descargar_datos.py

Solo usa la biblioteca estándar de Python. Si un archivo ya existe, no lo
vuelve a bajar (bórralo para forzar la descarga).
"""

import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "datos"

# Varios portales del Estado peruano (gob.pe) rechazan clientes que no parecen
# un navegador, así que se envía un User-Agent de navegador.
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"
)

ARCHIVOS = [
    # (url, nombre local)
    (
        "https://www.datosabiertos.gob.pe/sites/default/files/"
        "Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
        "compromisos-dialogo_jun2026.csv",
    ),
    (
        "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
        "gadm41_PER_1.json.zip",
    ),
    (
        "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
        "gadm41_PER_3.json.zip",
    ),
    (
        "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/"
        "per_ppp_2000_1km_Aggregated.tif",
        "per_ppp_2000_1km_Aggregated.tif",
    ),
    (
        "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/"
        "per_ppp_2020_1km_Aggregated.tif",
        "per_ppp_2020_1km_Aggregated.tif",
    ),
]

INTENTOS = 3


def tamano(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.1f} {unidad}" if unidad != "B" else f"{n} B"
        n /= 1024


def bajar(url: str, destino: Path) -> None:
    """Descarga url a destino; escribe primero a .part para no dejar archivos a medias."""
    parcial = destino.with_name(destino.name + ".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": UA})
    ultimo_error = None
    for intento in range(1, INTENTOS + 1):
        try:
            with urllib.request.urlopen(peticion, timeout=60) as resp, open(parcial, "wb") as f:
                while bloque := resp.read(1024 * 1024):
                    f.write(bloque)
            parcial.replace(destino)
            return
        except urllib.error.HTTPError as e:
            ultimo_error = f"HTTP {e.code} {e.reason}"
            if 400 <= e.code < 500:  # error del cliente: reintentar no sirve
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            ultimo_error = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
        if intento < INTENTOS:
            time.sleep(3 * intento)
    parcial.unlink(missing_ok=True)
    raise RuntimeError(ultimo_error)


def main() -> int:
    DATOS.mkdir(exist_ok=True)
    fallos = []
    for url, nombre in ARCHIVOS:
        destino = DATOS / nombre
        if destino.exists():
            print(f"[ya existe] {nombre:40} {tamano(destino.stat().st_size)}")
        else:
            print(f"[bajando]   {nombre} ...", flush=True)
            try:
                bajar(url, destino)
            except RuntimeError as e:
                print(f"[FALLÓ]     {nombre}: {e}")
                fallos.append((nombre, str(e)))
                continue
            print(f"[ok]        {nombre:40} {tamano(destino.stat().st_size)}")

        if destino.suffix == ".zip":
            try:
                with zipfile.ZipFile(destino) as z:
                    for info in z.infolist():
                        z.extract(info, DATOS)
                        print(f"  -> {info.filename:37} {tamano(info.file_size)}")
            except zipfile.BadZipFile:
                print(f"[FALLÓ]     {nombre}: no es un .zip válido")
                fallos.append((nombre, "zip inválido"))

    if fallos:
        print(f"\n{len(fallos)} archivo(s) fallaron:")
        for nombre, motivo in fallos:
            print(f"  - {nombre}: {motivo}")
        return 1
    print("\nTodo descargado en", DATOS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
