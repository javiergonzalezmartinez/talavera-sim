"""Comprueba el horario que el modelo le pone a cada tipo de negocio contra el que dicen los locales reales.

El simulador supone que una panadería abre a las 7 y cierra a las 20. Eso es un supuesto de trabajo, y de
él depende cuánta gente pasa por delante mientras la tienda está abierta. Este script baja de OpenStreetMap
los locales de Talavera que declaran su horario (`opening_hours`), los traduce a la categoría del simulador
y compara la mediana real con el supuesto. Escribe ``datos/horarios_osm.json``.

Uso:  PYTHONPATH=. python3 scripts/horarios_osm.py
"""
from __future__ import annotations

import collections
import json
import re
import statistics
import urllib.parse
import urllib.request

CONSULTA = """[out:json][timeout:60];
area["name"="Talavera de la Reina"]["boundary"="administrative"]->.a;
(node(area.a)["shop"]["opening_hours"];way(area.a)["shop"]["opening_hours"];
 node(area.a)["amenity"~"restaurant|cafe|bar|fast_food"]["opening_hours"];
 way(area.a)["amenity"~"restaurant|cafe|bar|fast_food"]["opening_hours"];);
out tags center;"""

#: Etiqueta de OpenStreetMap -> categoría del simulador.
CATEGORIA = {
    "supermarket": "supermercado", "convenience": "supermercado", "greengrocer": "alimentacion_otros",
    "butcher": "alimentacion_otros", "deli": "alimentacion_otros", "bakery": "panaderia",
    "restaurant": "hosteleria", "cafe": "hosteleria", "bar": "hosteleria", "fast_food": "hosteleria",
    "hairdresser": "servicios_personales", "beauty": "servicios_personales",
    "car_repair": "automocion", "car": "automocion", "tyres": "automocion",
    "clothes": "moda", "shoes": "moda",
    "furniture": "hogar", "electronics": "hogar", "hardware": "hogar", "doityourself": "hogar",
    "pharmacy": "salud", "optician": "salud",
    "office": "oficinas", "bank": "banca", "school": "educacion",
}

#: El supuesto que usa el modelo (catalog.py), para comparar.
PLANTILLA = {
    "supermercado": (9, 21), "hosteleria": (8, 24), "servicios_personales": (9, 20), "panaderia": (7, 20),
    "moda": (10, 21), "hogar": (10, 21), "otros_comercio": (10, 20), "salud": (9, 21),
    "automocion": (9, 19), "alimentacion_otros": (9, 21), "oficinas": (8, 19), "banca": (8.5, 14),
    "educacion": (8, 17),
}


def horas(texto: str) -> tuple[float, float] | None:
    """(apertura, cierre) de un horario de OSM, con los tramos partidos unidos por mínimo y máximo."""
    tramos = re.findall(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", texto or "")
    if not tramos:
        return None
    abre = min(int(h) + int(m) / 60 for h, m, _, _ in tramos)
    cierra = max(int(h) + int(m) / 60 for _, _, h, m in tramos)
    if cierra <= abre:
        cierra += 24        # cierra de madrugada
    return round(abre, 2), round(cierra, 2)


def baja() -> dict:
    datos = urllib.parse.urlencode({"data": CONSULTA}).encode()
    peticion = urllib.request.Request("https://overpass-api.de/api/interpreter", data=datos,
                                      headers={"User-Agent": "talavera-sim/1.0 (horarios de comercio)"})
    with urllib.request.urlopen(peticion, timeout=120) as r:
        return json.load(r)


def main() -> None:
    crudo = baja()
    por_categoria = collections.defaultdict(list)
    for e in crudo.get("elements", []):
        t = e.get("tags", {})
        cat = CATEGORIA.get(t.get("shop") or t.get("amenity"))
        h = horas(t.get("opening_hours"))
        if cat and h:
            por_categoria[cat].append(h)
    salida = {}
    for cat, hs in por_categoria.items():
        abre = round(statistics.median(x[0] for x in hs), 2)
        cierra = round(statistics.median(x[1] for x in hs), 2)
        p = PLANTILLA.get(cat)
        salida[cat] = {"n": len(hs), "abre": abre, "cierra": cierra,
                       "plantilla": list(p) if p else None,
                       "desvio_abre": round(abre - p[0], 2) if p else None,
                       "desvio_cierra": round(cierra - p[1], 2) if p else None}
    datos = {"fuente": "OpenStreetMap, opening_hours de Talavera de la Reina",
             "fecha": "2026-12-31", "locales_con_horario": sum(v["n"] for v in salida.values()),
             "categorias": dict(sorted(salida.items(), key=lambda kv: -kv[1]["n"]))}
    with open("datos/horarios_osm.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
    print(f"{datos['locales_con_horario']} locales con horario legible en {len(salida)} categorías")
    print(f"{'categoría':22s}{'n':>4s}{'OSM':>14s}{'plantilla':>12s}{'desvío':>16s}")
    for cat, v in datos["categorias"].items():
        p = v["plantilla"]
        print(f"{cat:22s}{v['n']:4d}{v['abre']:6.1f}-{v['cierra']:5.1f}"
              f"{('%g-%g' % tuple(p)) if p else '–':>12s}"
              f"{('%+.1f / %+.1f' % (v['desvio_abre'], v['desvio_cierra'])) if p else '':>16s}")


if __name__ == "__main__":
    main()
