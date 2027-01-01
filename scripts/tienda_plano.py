"""El plano real de la Plaza del Reloj para la tienda en 3D.

Uso:  pip install pyarrow requests shapely && python3 scripts/tienda_plano.py [edición]

Baja de Overture Maps (que recoge OpenStreetMap, licencia ODbL) los edificios, árboles, setos, portales y negocios
que hay a menos de 95 m del centro de la plaza y escribe ``docs/tienda/js/plano.js`` en metros, con el origen en la
puerta de la tienda: ``x`` a lo largo de la fachada y ``z`` hacia dentro del local, igual que en ``escena.js``.
"""
from __future__ import annotations

import concurrent.futures as cf
import io
import json
import math
import re
import sys

import pyarrow.parquet as pq
import requests
import shapely
from shapely import affinity, wkb

CUBO = "https://overturemaps-us-west-2.s3.amazonaws.com/"
SALIDA = "docs/tienda/js/plano.js"
LON, LAT = -4.831183, 39.960300          # centro de la calle «Plaza del Reloj» en OpenStreetMap
CAJA = (-4.8327, -4.8297, 39.9591, 39.9615)
# La tienda se pone en el bajo del número 7, la fachada larga del lado norte: el anuncio del local no dice el número.
OESTE, ESTE, DESDE, ANCHO = (-16.9, 15.3), (-4.95, 22.75), 3.0, 8.0

S = requests.Session()
S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=32, max_retries=3))


class Remoto(io.RawIOBase):
    """Un fichero de S3 del que solo se leen los trozos que hacen falta."""
    def __init__(self, clave, n): self.k, self.n, self.p = clave, n, 0
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.p
    def seek(self, o, w=0):
        self.p = o if w == 0 else self.p + o if w == 1 else self.n + o
        return self.p
    def readinto(self, b):
        n = min(len(b), self.n - self.p)
        if n <= 0:
            return 0
        r = S.get(CUBO + self.k, headers={"Range": f"bytes={self.p}-{self.p + n - 1}"}, timeout=60).content
        b[:len(r)] = r
        self.p += len(r)
        return len(r)


def baja(edicion: str, tema: str) -> list[dict]:
    x = S.get(CUBO + f"?list-type=2&prefix=release/{edicion}/theme={tema}/&max-keys=1000", timeout=60).text
    x0, x1, y0, y1 = CAJA

    def uno(f):
        p = pq.ParquetFile(io.BufferedReader(Remoto(f[0], int(f[1])), 1 << 20))
        m, out = p.metadata, []
        ix = {m.schema.column(i).path: i for i in range(m.num_columns)}
        for g in range(m.num_row_groups):
            e = {c: m.row_group(g).column(ix["bbox." + c]).statistics for c in ("xmin", "xmax", "ymin", "ymax")}
            if e["xmin"].min <= x1 and e["xmax"].max >= x0 and e["ymin"].min <= y1 and e["ymax"].max >= y0:
                for d in p.read_row_group(g).to_pylist():
                    b = d["bbox"]
                    if b["xmin"] <= x1 and b["xmax"] >= x0 and b["ymin"] <= y1 and b["ymax"] >= y0:
                        out.append(d)
        return out
    with cf.ThreadPoolExecutor(24) as e:
        return [d for l in e.map(uno, re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", x, re.S)) for d in l]


KX, KY = 111320 * math.cos(math.radians(LAT)), 110950
largo = math.dist(OESTE, ESTE)
ux, uy = (ESTE[0] - OESTE[0]) / largo, (ESTE[1] - OESTE[1]) / largo      # a lo largo de la fachada, hacia el este
ox, oy = OESTE[0] + ux * (DESDE + ANCHO), OESTE[1] + uy * (DESDE + ANCHO)  # la esquina x=0 de la tienda
# x de la escena va hacia el oeste (-u); z, hacia dentro (-uy, ux)


def local(g):
    """Grados → metros → ejes de la tienda."""
    g = affinity.affine_transform(g, [KX, 0, 0, KY, -LON * KX, -LAT * KY])
    return affinity.affine_transform(g, [-ux, -uy, -uy, ux, ux * ox + uy * oy, uy * ox - ux * oy])


def cerca(ds, r):
    centro, out = local(shapely.Point(LON, LAT)), []
    for d in ds:
        g = local(wkb.loads(d["geometry"]))
        if g.distance(centro) < r:
            out.append((g, d))
    return sorted(out, key=lambda a: a[0].distance(centro))


red = lambda ps: [[round(x, 2), round(y, 2)] for x, y in ps]


def anillo(g):
    c = list(shapely.geometry.polygon.orient(g.simplify(.12)).exterior.coords)
    return c[:-1]


def main() -> None:
    ed = sys.argv[1] if len(sys.argv) > 1 else "2026-12-16.0"
    temas = ["buildings/type=building", "places/type=place", "base/type=infrastructure", "base/type=land",
             "transportation/type=segment", "addresses/type=address"]
    with cf.ThreadPoolExecutor(6) as e:
        ed_, lo, inf, tie, seg, dirs = e.map(lambda t: baja(ed, t), temas)
    casas = [(g, d) for g, d in cerca(ed_, 95) if g.area > 12]
    toldo = [(g, d) for g, d in casas if d.get("class") == "shelter"]
    casas = [(g, d) for g, d in casas if d.get("class") != "shelter"]
    todo = shapely.unary_union([g.buffer(.05) for g, _ in casas])
    portales = [{"calle": d["street"].title(), "num": d["number"], "p": red(g.coords)[0]} for g, d in cerca(dirs, 75)]
    for p in portales:                     # cada portal, a su edificio más cercano
        p["_e"] = min(range(len(casas)), key=lambda i: casas[i][0].distance(shapely.Point(p["p"])))
    edificios = []
    for i, (g, d) in enumerate(casas):
        c = anillo(g)
        libre = []
        for a, b in zip(c, c[1:] + c[:1]):
            l = math.dist(a, b)
            if l < .05:
                libre.append(0)
                continue
            nx, ny = (b[1] - a[1]) / l, -(b[0] - a[0]) / l
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            libre.append(int(all(not todo.contains(shapely.Point(m[0] + nx * k, m[1] + ny * k)) for k in (.5, 1.6, 3.2))))
        suyos = [p for p in portales if p["_e"] == i]
        edificios.append({"p": red(c), "f": libre, "m2": round(g.area), "plantas": d.get("num_floors"),
                          "nombre": (d.get("names") or {}).get("primary"), "clase": d.get("class"),
                          "dir": sorted({p["calle"] + " " + p["num"] for p in suyos})})
    portales = [{k: v for k, v in p.items() if k != "_e"} for p in portales]
    infra = cerca(inf, 60)
    quiosco = [red(anillo(g)) for g, d in cerca(ed_, 40) if (d.get("names") or {}).get("primary") == "ONCE"]
    plano = {
        "generado": ed, "norte": [round(-uy, 5), round(ux, 5)], "este": [round(-ux, 5), round(-uy, 5)], "lat": LAT, "lon": LON,
        "edificios": edificios, "portales": portales, "quiosco": quiosco[0] if quiosco else None,
        "marquesina": red(anillo(toldo[0][0])) if toldo else None,
        "setos": [red(anillo(g)) for g, d in infra if d["class"] == "hedge"],
        "parada": next((red(g.coords)[0] for g, d in infra if d["class"] == "bus_stop"), None),
        "arboles": [red(g.coords)[0] for g, d in cerca(tie, 60) if g.geom_type == "Point" and d.get("class") == "tree"],
        "calles": [{"n": (d.get("names") or {}).get("primary"), "c": d["class"], "p": red(g.coords)}
                   for g, d in cerca(seg, 60) if g.geom_type == "LineString" and d.get("names")],
        "negocios": [{"n": d["names"]["primary"], "que": d.get("basic_category"), "p": red(g.coords)[0],
                      "dir": (d["addresses"] or [{}])[0].get("freeform")}
                     for g, d in cerca(lo, 62) if d.get("operating_status") != "permanently_closed"],
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write("// Lo escribe scripts/tienda_plano.py. Datos de OpenStreetMap (ODbL) y Overture Maps. No se toca a mano.\n"
                '(function (r, v) { if (typeof module === "object" && module.exports) module.exports = v; else r.TIENDA_PLANO = v; })'
                '(typeof self !== "undefined" ? self : this, ' + json.dumps(plano, ensure_ascii=False, separators=(",", ":")) + ");\n")
    print(len(edificios), "edificios,", len(plano["arboles"]), "árboles,", len(plano["negocios"]), "negocios")


if __name__ == "__main__":
    main()
