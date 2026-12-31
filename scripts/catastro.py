"""Locales comerciales de cada calle según el Catastro, para saber cuántos están vacíos.

Uso:  PYTHONPATH=. python3 scripts/catastro.py fichero.CAT[.gz|.zip]

El fichero de Talavera se baja gratis de la sede electrónica del Catastro («Descarga de información
alfanumérica por municipio, formato CAT»). Son líneas de 1.000 caracteres: las que empiezan por 11 son las
parcelas, con su calle; las que empiezan por 14, cada local o vivienda, con su uso, su planta y sus metros.
No trae propietarios. Escribe ``datos/catastro.json``.
"""
from __future__ import annotations

import collections
import difflib
import gzip
import json
import statistics
import sys
import zipfile

from scripts.locales_overture import sin_tildes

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


#: Palabras que el callejero pone delante o detrás y que no distinguen una calle de otra. Se quitan en
#: los dos lados: el Catastro escribe «CORREDERA CRISTO» y el mapa «Calle Corredera del Cristo».
RUIDO = __import__("re").compile(
    r"\b(CALLE|CL|AVENIDA|AV|PLAZA|PZ|PLAZUELA|PASEO|PS|CAMINO|CM|TRAVESIA|TR|RONDA|RD|GLORIETA|GL|"
    r"CALLEJON|CJ|PASAJE|PJ|BARRIO|BO|URBANIZACION|UR|CARRETERA|CTRA|CRTA|POLIGONO|PARQUE|PQ|"
    r"CORREDERA|PASADIZO|COSTANILLA|SUBIDA|BAJADA|CUESTA|PARROQUIA|DE|DEL|LA|LAS|LOS|EL|Y)\b")


def clave(nombre: str) -> str:
    """Nombre de calle reducido a lo que la identifica, igual para el Catastro y para el mapa."""
    s = sin_tildes(nombre or "").upper()
    s = __import__("re").sub(r"[^A-Z0-9 ]", " ", s)
    return " ".join(RUIDO.sub(" ", s).split())


def empareja(calle: str, candidatos: list[tuple[str, str, int]]) -> str | None:
    """A qué calle del mapa corresponde un nombre del Catastro.

    El Catastro abrevia («CAP LUQUE», «FEDERICO G LORCA», «JUSTINIANO LPEZ BREA») y a veces escribe mal
    («FRACISCO AGUIRRE»), así que primero se busca el nombre normalizado y, si no aparece, el más parecido.
    Cuando dos calles del mapa se normalizan igual («Calle de San Francisco» y «Callejón de San Francisco»),
    se queda la que tiene más negocios, que es la que la gente llama así."""
    k = clave(calle)
    if not k:
        return None
    iguales = [c for c in candidatos if c[0] == k]
    if iguales:
        return max(iguales, key=lambda c: c[2])[1]
    mejor, nota = None, 0.0
    for v, nombre, _ in candidatos:
        r = difflib.SequenceMatcher(None, k, v).ratio()
        if r > nota:
            mejor, nota = nombre, r
    return mejor if nota >= 0.86 else None


def main(ruta: str) -> None:
    with open("docs/data.json", encoding="utf-8") as fh:
        datos = json.load(fh)
    negocios = collections.Counter(b.get("s") or "" for b in datos["biz"])
    candidatos = [(clave(n), n, negocios.get(n, 0)) for n in datos["names"] if clave(n)]
    calles, fuera, dudosas = collections.defaultdict(list), 0, []
    for calle, locales in lee(lineas(ruta)).items():
        if nombre := empareja(calle, candidatos):
            calles[nombre] += locales
        else:
            fuera += len(locales)
            dudosas.append((calle, len(locales)))
    salida = {"calles": [{"calle": c, "locales": len(ls), "m2": round(statistics.median(x["m2"] for x in ls)),
                          "m2_total": sum(x["m2"] for x in ls)}
                         for c, ls in sorted(calles.items(), key=lambda kv: -len(kv[1]))],
              "total": sum(map(len, calles.values())),
              "total_m2": sum(x["m2"] for ls in calles.values() for x in ls),
              "sin_calle": fuera}
    with open("datos/catastro.json", "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)
    # y lo mismo, en el formato que carga la página
    with open("docs/catastro.js", "w", encoding="utf-8") as fh:
        fh.write("window.CATASTRO=")
        json.dump({"calles": {c["calle"]: {"locales": c["locales"], "m2": c["m2"], "m2_total": c["m2_total"]}
                              for c in salida["calles"]},
                   "total": salida["total"], "total_m2": salida["total_m2"], "sin_calle": salida["sin_calle"]},
                  fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(f"{salida['total']} locales a pie de calle en {len(calles)} calles "
          f"({salida['total_m2']:,} m²); {fuera} en calles que el mapa no tiene o no he sabido emparejar".replace(",", "."))
    for calle, n in sorted(dudosas, key=lambda x: -x[1])[:6]:
        print(f"   sin calle en el mapa: {calle} ({n})")


if __name__ == "__main__":
    main(*sys.argv[1:])
