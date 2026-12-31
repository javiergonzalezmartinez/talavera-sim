"""Locales comerciales de cada calle según el Catastro, para saber cuántos están vacíos.

Uso:  PYTHONPATH=. python3 scripts/catastro.py fichero.CAT[.gz|.zip]

El fichero de Talavera se baja gratis de la sede electrónica del Catastro («Descarga de información
alfanumérica por municipio, formato CAT»). Son líneas de 1.000 caracteres: las que empiezan por 11 son las
parcelas, con su calle; las que empiezan por 14, cada local o vivienda, con su uso, su planta y sus metros.
No trae propietarios. Escribe ``datos/catastro.json``.
"""
from __future__ import annotations

import collections
import gzip
import json
import statistics
import sys
import zipfile

from scripts.locales_overture import via

MUNICIPIO_INE = "165"
#: Primera letra del código de destino: C es comercio y G, ocio y hostelería.
USOS = {"C": "comercio", "G": "hostelería"}
A_PIE_DE_CALLE = {"00", "0", "BJ", "B", "BA", "LO", "LC"}
MINIMO_M2 = 15


def campo(linea: str, desde: int, largo: int) -> str:
    """Las posiciones del formato CAT empiezan a contar en 1."""
    return linea[desde - 1:desde - 1 + largo].strip()


def lineas(ruta: str):
    if ruta.lower().endswith(".zip"):
        with zipfile.ZipFile(ruta) as z:
            nombre = next(n for n in z.namelist() if n.upper().endswith((".CAT", ".TXT", ".CAT.GZ")))
            datos = z.read(nombre)
        yield from (gzip.decompress(datos) if nombre.lower().endswith(".gz") else datos).decode("latin-1").splitlines()
        return
    with (gzip.open if ruta.lower().endswith(".gz") else open)(ruta, "rt", encoding="latin-1") as fh:
        yield from fh


def lee(filas) -> dict[str, list[dict]]:
    """Locales a pie de calle de cada vía, con su uso y sus metros."""
    calle_de, locales = {}, []
    for f in filas:
        tipo, parcela = f[:2], campo(f, 31, 14)
        if tipo == "11" and campo(f, 81, 3) == MUNICIPIO_INE:
            calle_de[parcela] = campo(f, 161, 28)
        elif tipo == "14":
            uso, metros = campo(f, 71, 3)[:1], campo(f, 84, 7)
            if uso in USOS and campo(f, 65, 3) in A_PIE_DE_CALLE and metros.isdigit() and int(metros) >= MINIMO_M2:
                locales.append((parcela, {"uso": USOS[uso], "m2": int(metros)}))
    salida = collections.defaultdict(list)
    for parcela, local in locales:      # las parcelas pueden venir después que sus locales
        if parcela in calle_de:
            salida[calle_de[parcela]].append(local)
    return salida


def main(ruta: str) -> None:
    with open("docs/data.json", encoding="utf-8") as fh:
        nombres = {via(n): n for n in json.load(fh)["names"]}
    calles, fuera = collections.defaultdict(list), 0
    for calle, locales in lee(lineas(ruta)).items():
        if nombre := nombres.get(via(calle)):
            calles[nombre] += locales
        else:
            fuera += len(locales)
    salida = {"calles": [{"calle": c, "locales": len(ls), "m2": round(statistics.median(x["m2"] for x in ls)),
                          "m2_total": sum(x["m2"] for x in ls)}
                         for c, ls in sorted(calles.items(), key=lambda kv: -len(kv[1]))],
              "total": sum(map(len, calles.values())),
              "total_m2": sum(x["m2"] for ls in calles.values() for x in ls),
              "sin_calle": fuera}
    with open("datos/catastro.json", "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)
    print(f"{salida['total']} locales a pie de calle en {len(calles)} calles "
          f"({salida['total_m2']:,} m²); {fuera} en calles que el mapa no tiene".replace(",", "."))


if __name__ == "__main__":
    main(*sys.argv[1:])
