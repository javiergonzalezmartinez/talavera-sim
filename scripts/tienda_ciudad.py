"""La ciudad alrededor de la plaza, para llegar andando a la Basílica del Prado y al puente de Santa Catalina.

Uso:  python3 scripts/tienda_ciudad.py [edición]      (mismos requisitos que tienda_plano.py)

Escribe ``docs/tienda/js/ciudad.js``: edificios, calles, árboles, parques y río de Overture Maps y OpenStreetMap (ODbL) en
los ejes de la tienda. Las coordenadas van en decímetros y como diferencias con el punto anterior, para que pesen poco.
Los 111 edificios de alrededor de la plaza no se repiten: están, con más detalle, en ``plano.js``.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import math
import os
import re
import sys

import numpy as np
import shapely
from shapely import wkb

import tienda_alturas as th
import tienda_ign as ig
import tienda_plano as tp

SALIDA = "docs/tienda/js/ciudad.js"
CAJA = (-4.8400, -4.8170, 39.9515, 39.9665)
CAMINOS = [
    [(-4.83112, 39.96043), (-4.8298, 39.9613), (-4.8283, 39.9622), (-4.8262, 39.9616), (-4.8236, 39.9611), (-4.8203, 39.9614)],
    [(-4.83112, 39.96043), (-4.8318, 39.9594), (-4.8324, 39.9579), (-4.8306, 39.9566), (-4.8294, 39.9550), (-4.8292, 39.9540)],
]
HITOS = {
    "Basílica Nuestra Señora del Prado": "basilica", "Iglesia de Santa María La Mayor": "colegial", "Iglesia de San Francisco": "iglesia",
    "Convento de Santa Catalina": "convento", "Museo de Cerámica Ruiz de Luna": "museo", "Puerta de Zamora": "puerta",
    "El Corte Inglés": "corte", "Edificio de La Paz": "", "Teatro Victoria": "", "Casa de la Juventud": "", "Mercado de Abastos": "",
    "Palacio de los Marqueses de Villatoya": "", "Iglesia de Santiago el Nuevo": "iglesia", "Liceo de San Agustín": "iglesia",
    "Centro Cultural Rafael Morales": "", "Estación de Autobuses de Talavera de la Reina": "", "Multicines Calderón": "",
    "Templete de Música": "templete", "Hotel Be Live City": "", "Centro Regional de Innovación Digital": "",
}


def dm(ps):
    """Puntos en metros → decímetros, cada uno respecto al anterior."""
    out, a = [], (0, 0)
    for x, y in ps:
        b = (round(x * 10), round(y * 10))
        out += [b[0] - a[0], b[1] - a[1]]
        a = b
    return out


def anillo(g, tol):
    s = g.simplify(tol)
    if s.is_empty or s.geom_type != "Polygon":
        s = g
    return dm(sin_patio(s))


def sin_patio(g, minimo=25):
    """Un edificio con patio, dicho con un solo anillo: se entra al patio por una rendija sin anchura. Sin esto, el patio saldría techado."""
    g = shapely.geometry.polygon.orient(g); r = list(g.exterior.coords)[:-1]; hs = [list(i.coords)[:-1] for i in g.interiors if shapely.Polygon(i).area > minimo]
    while hs:
        _, k, i, j = min((math.hypot(a[0] - b[0], a[1] - b[1]), k, i, j) for k, h in enumerate(hs) for i, a in enumerate(r) for j, b in enumerate(h))
        h = hs.pop(k); r = r[:i + 1] + h[j:] + h[:j + 1] + r[i:]
    return r


def partes(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon"]


def main() -> None:
    ed = sys.argv[1] if len(sys.argv) > 1 else "2026-12-16.0"
    tp.CAJA = CAJA
    temas = ["buildings/type=building", "base/type=land", "transportation/type=segment", "base/type=water", "base/type=land_use",
             "base/type=infrastructure"]
    with cf.ThreadPoolExecutor(6) as e:
        casas, tierra, calles, agua, usos, infra = e.map(lambda t: tp.baja(ed, t), temas)
    loc = lambda d: shapely.make_valid(tp.local(wkb.loads(d["geometry"])))
    nombre = lambda d: (d.get("names") or {}).get("primary")
    centro = tp.local(shapely.Point(tp.LON, tp.LAT))
    zona = shapely.unary_union([tp.local(shapely.LineString(c)).buffer(105) for c in CAMINOS] + [centro.buffer(210)])
    ver = shapely.unary_union([tp.local(shapely.LineString(c)).buffer(190) for c in CAMINOS] + [centro.buffer(300)])
    ruta = f"{sys.argv[2] if len(sys.argv) > 2 else 'datos'}/lidar.json"; laser = {k: float(np.median(v)) for k, v in json.load(open(ruta)).items() if v and np.median(v) > 2} if os.path.exists(ruta) else {}      # de tienda_ign.py
    ed_, lejos, macizo, plantas = [], [], [], []; mallas = ig.en_ejes(ruta[:-11])
    mide = th.estimador(casas)
    for d in casas:
        for g in partes(loc(d)):
            n = nombre(d)
            macizo.append(g)
            if g.area > 140 and not g.intersects(zona) and g.distance(centro) < 900:     # el resto del casco, solo para el horizonte
                lejos.append([anillo(g, 2.2), round((d.get("height") or (d.get("num_floors") or 0) * 3.1))])
            if g.area <= 12 or not (g.intersects(zona) or n in HITOS) or d.get("class") == "shelter" and n not in HITOS:
                continue
            if g.distance(centro) < 95:
                continue                                    # está en plano.js
            h = d.get("height") or (d["num_floors"] * 3.1 + 1.2 if d.get("num_floors") else 0)
            q = ig.partes(g, mallas[d["id"]]) if d["id"] in mallas and n not in HITOS and d.get("class") not in ("church", "chapel", "temple") else []
            if len(q) > 1:                                  # torre y bajos, según el láser
                for t, m in q:
                    ed_.append([anillo(t, .45), round(max(3, m - .3)), 0] + ([n] if n else [])); plantas.append(0)
                continue
            ed_.append([anillo(g, .45), round(h), 1 if d.get("class") in ("church", "chapel", "temple") else 0] + ([n] if n else []))
            c = (d["geometry"] if hasattr(d["geometry"], "geom_type") else wkb.loads(d["geometry"])).centroid
            plantas.append(0 if h else th.redondea(ig.plantas(laser[d['id']]) if d['id'] in laser else mide(c.x, c.y), g.area, d.get("class"), n))
    vias = []
    for d in calles:
        if d.get("subtype") != "road" or d.get("class") in ("motorway", "steps"):
            continue
        g = loc(d).intersection(zona)
        for l in getattr(g, "geoms", [g]):
            if l.geom_type == "LineString" and l.length > 6:
                vias.append([dm(l.simplify(.4).coords), {"primary": 3, "secondary": 3, "tertiary": 2, "residential": 2, "living_street": 1}.get(d["class"], 0)] + ([nombre(d)] if nombre(d) else []))
    arboles = [g for g in (loc(d) for d in tierra if d.get("class") == "tree") if g.within(zona) and g.distance(centro) > 62]
    verde = [(d, p) for d in usos if d.get("class") in ("park", "grass", "village_green", "garden") for p in partes(loc(d).intersection(ver)) if p.area > 60]
    rio = [(d, p) for d in agua for p in partes(loc(d).intersection(ver)) if p.area > 25]
    orillas = [(d, p) for d in agua if d.get("class") == "river" for p in partes(loc(d).intersection(centro.buffer(1300))) if p.area > 25]
    puentes = [(nombre(d), loc(d)) for d in calles if nombre(d) in ("Puente de Santa Catalina", "Puente de la Reina Sofía")]
    fuentes = [[*(round(v, 1) for v in loc(d).centroid.coords[0]), nombre(d) or ""] for d in infra if d.get("class") in ("fountain", "artwork") and loc(d).within(zona)]
    # el terreno: lo que no es río, y dentro de él lo urbanizado
    rios = shapely.unary_union([p for _, p in orillas])
    suelo = centro.buffer(1250, 24).difference(rios)
    urbano = shapely.unary_union([g.buffer(22, 2) for g in macizo if g.distance(centro) < 1100]).buffer(-6).intersection(suelo).simplify(2)
    conhuecos = lambda p, tol: [dm(list(r.coords)[:-1]) for q in [shapely.geometry.polygon.orient(p.simplify(tol) if tol else p)] for r in [q.exterior, *[i for i in q.interiors if shapely.Polygon(i).area > 150]]]
    c = {
        "tierra": [conhuecos(p, 0) for p in partes(suelo.simplify(1.5)) if p.area > 200], "urbano": [conhuecos(p, 0) for p in partes(urbano) if p.area > 400], "lejos": lejos,
        "generado": ed, "edificios": ed_, "plantas": plantas, "vias": vias, "arboles": dm([g.coords[0] for g in sorted(arboles, key=lambda g: g.coords[0])]),
        "verde": [anillo(p, .8) for _, p in verde], "agua": [[anillo(p, .8), nombre(d) or ""] for d, p in rio if d.get("class") != "river"] + [[anillo(p, 1.5), nombre(d) or "Río Tajo"] for d, p in orillas],
        "puentes": [[n, tp.red(l.coords)] for n, g in puentes for l in getattr(g, "geoms", [g])], "fuentes": fuentes,
        "hitos": {n: [*(round(v, 1) for v in loc(next(d for d in casas if nombre(d) == n)).centroid.coords[0]), t] for n, t in HITOS.items() if any(nombre(d) == n for d in casas)},
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write("// Lo escribe scripts/tienda_ciudad.py. Datos de OpenStreetMap (ODbL) y Overture Maps. No se toca a mano.\n"
                '(function (r, v) { if (typeof module === "object" && module.exports) module.exports = v; else r.TIENDA_CIUDAD = v; })'
                '(typeof self !== "undefined" ? self : this, ' + re.sub(r"(?<=\d)\.0(?=[,\]])", "", json.dumps(c, ensure_ascii=False, separators=(",", ":"))) + ");\n")
    print(len(ed_), "edificios,", len(vias), "calles,", len(arboles), "árboles,", len(verde), "parques")
    print({k: len(json.dumps(v)) for k, v in c.items()}, c["hitos"])
    print(c["puentes"])
    print(c["agua"][-1][1], round(math.hypot(*c["hitos"]["Basílica Nuestra Señora del Prado"][:2])))


if __name__ == "__main__":
    main()
