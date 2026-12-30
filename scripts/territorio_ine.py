"""Datos del INE que dependen del mapa: vecinos y renta por sección censal, comarca y turistas.

Uso:  python3 -m pip install pyshp pyproj openpyxl && python3 scripts/territorio_ine.py
Deja datos/secciones.json, datos/comarca.json y datos/turismo.json. Baja unos 150 MB a raw/ine/.
Solo hace falta para actualizar los datos: el simulador lee los .json ya hechos.
"""
from __future__ import annotations

import collections
import io
import json
import math
import os
import re
import sys
import zipfile

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "."]
from estadisticas_ine import baja, series  # noqa: E402
from talavera_sim import economics as eco  # noqa: E402
from talavera_sim.geo import Projection, simplify  # noqa: E402

MUNICIPIO = "45165"
SECCIONADO = "https://www.ine.es/prodyser/cartografia/seccionado_2026.zip"
MOVILES = "https://www.ine.es/experimental/turismo_moviles/exp_tmov_{}_mun_2025.xlsx"
CAMPOS = {"Población": "poblacion", "Renta neta media por persona": "renta",
          "Porcentaje de población menor de 18 años": "menores_pct",
          "Porcentaje de población de 65 y más años": "mayores_pct",
          "Porcentaje de hogares unipersonales": "solos_pct", "Tamaño medio del hogar": "hogar"}
#: Provincias alrededor de Talavera en las que se busca comercio que compite con el suyo.
PROVINCIAS = ("45", "05", "10", "28", "13", "02", "16", "19", "37", "40", "06")


def secciones_shp():
    import shapefile
    z = zipfile.ZipFile(io.BytesIO(baja(SECCIONADO)))
    parte = {ext: io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith("." + ext))))
             for ext in ("shp", "dbf", "shx")}
    return shapefile.Reader(**parte, encoding="utf-8")


def atlas() -> tuple[dict, dict]:
    """Renta (tabla 31241) y demografía (31249) del Atlas de distribución de renta, 2024."""
    secs, zonas = {}, {}
    for tabla in (31241, 31249):
        for nombre, datos in series(tabla):
            m = re.match(r"(Talavera de la Reina)( sección (\d+))?\. (.+)", nombre)
            if not m or not datos:
                continue
            campo = CAMPOS.get(m[4].replace("Dato base.", "").strip(" ."))
            if campo:
                (secs.setdefault(m[3], {}) if m[3] else zonas.setdefault("talavera", {}))[campo] = datos[0]["Valor"]
    for tabla in (53689, 53776):
        for nombre, datos in series(tabla):
            m = re.match(r"(Total Nacional|Castilla - La Mancha)\. (.+)", nombre)
            campo = m and CAMPOS.get(m[2].replace("Dato base.", "").strip(" ."))
            if campo and datos:
                zonas.setdefault("es" if "Nacional" in m[1] else "clm", {})[campo] = datos[0]["Valor"]
    return secs, zonas


def secciones(sf) -> None:
    import pyproj
    a_geo = pyproj.Transformer.from_crs(25830, 4326, always_xy=True)
    proj = Projection(*eco.CENTER)
    datos, zonas = atlas()
    filas = []
    for sr in sf.iterShapeRecords():
        if sr.record["CUMUN"] != MUNICIPIO:
            continue
        cod = sr.record["CDIS"] + sr.record["CSEC"]
        pts, cortes = sr.shape.points, list(sr.shape.parts) + [len(sr.shape.points)]
        anillos = []
        for i, j in zip(cortes, cortes[1:]):
            lon, lat = a_geo.transform(*zip(*pts[i:j]))
            anillos.append([[round(x, 1), round(y, 1)] for x, y in
                            simplify([proj.to_xy(b, a) for a, b in zip(lon, lat)], 2.0)])
        filas.append({"seccion": cod, **datos[cod], "anillos": anillos})
    with open("datos/secciones.json", "w", encoding="utf-8") as fh:
        json.dump({"ano": 2024, "zonas": zonas, "secciones": filas}, fh, ensure_ascii=False, separators=(",", ":"))
    print("secciones", len(filas), "habitantes", round(sum(f["poblacion"] for f in filas)))


def comarca(sf) -> None:
    """Cuánta gente de fuera compra en Talavera, con la ley de gravitación comercial de Reilly.

    Cada pueblo reparte sus compras entre los municipios de alrededor en proporción a sus
    empresas de comercio y hostelería y en proporción inversa al cuadrado de la distancia.
    """
    centros = collections.defaultdict(lambda: [0.0, 0.0, 0, ""])
    for r, s in zip(sf.iterRecords(), sf.iterShapes()):
        if r["CPRO"] in PROVINCIAS:
            b, c = s.bbox, centros[r["CUMUN"]]
            c[0] += (b[0] + b[2]) / 2
            c[1] += (b[1] + b[3]) / 2
            c[2] += 1
            c[3] = r["NMUN"]
    pob, comercio, total = {}, {}, {}
    for nombre, d in series(29005):
        m = re.match(r"(.+)\. Total\. Total habitantes\. Personas", nombre)
        if m and d and d[0]["Valor"]:
            pob[m[1]] = max(pob.get(m[1], 0), d[0]["Valor"])
    for nombre, d in series(82329):
        if not d or not d[0]["Valor"]:
            continue
        if m := re.match(r"Comercio, transporte y hostelería\. Total\. Total\. Empresas\. (.+?)\.?$", nombre):
            comercio[m[1]] = max(comercio.get(m[1], 0), d[0]["Valor"])
        elif m := re.match(r"(.+)\. Total\. Total\. Total CNAE\. Empresas", nombre):
            total[m[1]] = max(total.get(m[1], 0), d[0]["Valor"])
    # los municipios pequeños solo publican el total de empresas: se les pone la proporción de Talavera
    prop = comercio["Talavera de la Reina"] / total["Talavera de la Reina"]
    mun = [(n, x / k, y / k, pob[n], comercio.get(n) or total[n] * prop)
           for x, y, k, n in centros.values() if n in pob and (n in comercio or n in total)]
    yo = next(m for m in mun if m[0] == "Talavera de la Reina")

    def km(a, b):   # por carretera, un 25% más que en línea recta; dentro del municipio, 4 km
        return max(4.0, math.hypot(a[1] - b[1], a[2] - b[2]) / 1000 * 1.25)
    filas = []
    for i in mun:
        if km(i, yo) > 110:
            continue
        cuota = (yo[4] / km(i, yo) ** 2) / sum(j[4] / km(i, j) ** 2 for j in mun if km(i, j) < 160)
        filas.append({"municipio": i[0], "habitantes": round(i[3]), "km": round(km(i, yo)), "cuota": round(cuota, 3)})
    casa = next(f for f in filas if f["municipio"] == yo[0])
    fuera = sorted((f for f in filas if f is not casa), key=lambda f: -f["cuota"] * f["habitantes"])
    datos = {"retencion": casa["cuota"],
             "equivalentes": round(sum(f["cuota"] * f["habitantes"] for f in fuera)),
             "municipios": len(fuera), "principales": fuera[:20]}
    with open("datos/comarca.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
    print("comarca", datos["equivalentes"], "habitantes equivalentes; retención", datos["retencion"])


def turismo() -> None:
    """Turistas que duermen en Talavera, por la posición de los móviles (INE, 2025)."""
    import openpyxl
    salida = {"ano": 2025}
    for clave, fichero in (("nacionales", "interno"), ("extranjeros", "receptor")):
        libro = openpyxl.load_workbook(io.BytesIO(baja(MOVILES.format(fichero))), read_only=True)
        meses, origen = collections.Counter(), collections.Counter()
        for hoja in libro:
            cab = None
            for fila in hoja.iter_rows(values_only=True):
                if cab is None:
                    if fila and str(fila[0]).lower() == "mes":
                        cab = [str(c) for c in fila]
                        dest = next(i for i, c in enumerate(cab) if "dest" in c and "cod" in c and "prov" not in c)
                        n = cab.index("turistas")
                    continue
                if str(fila[dest]) != MUNICIPIO:
                    continue
                if clave == "nacionales" or fila[2] == "Total":
                    meses[fila[0]] += fila[n] or 0
                if not str(fila[2]).startswith("Total"):
                    origen[fila[2]] += fila[n] or 0
        salida[clave] = {"total": sum(meses.values()), "meses": [meses[m] for m in sorted(meses)],
                         "origen": origen.most_common(8)}
        print("turismo", clave, salida[clave]["total"])
    with open("datos/turismo.json", "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    lector = secciones_shp()
    secciones(lector)
    comarca(lector)
    turismo()
