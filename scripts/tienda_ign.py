"""Del Instituto Geográfico Nacional (CC BY 4.0 scne.es): la altura de cada edificio, medida con láser desde un avión, y la foto aérea.

  · Alturas: Mapa LiDAR, servicio WMS con consulta por punto (modelo normalizado de edificación, 2,5 metros por píxel). Se pregunta
    por uno a cinco puntos del interior de cada edificio y se guarda la mediana.
  · Foto: PNOA de máxima actualidad, a la resolución que se pida.
Todo queda guardado en la carpeta de trabajo para no volver a pedirlo.
"""
from __future__ import annotations

import concurrent.futures as cf
import io
import json
import os
import re
import time

import numpy as np
import requests
import shapely
from shapely import affinity
from PIL import Image

LIDAR = "https://wms-mapa-lidar.idee.es/lidar"
PNOA = "https://www.ign.es/wms-inspire/pnoa-ma"
S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))


def _pide(url, **q):
    for k in range(4):
        try:
            r = S.get(url, params={"service": "WMS", "version": "1.3.0", "styles": "", "crs": "EPSG:25830", **q}, timeout=60)
            if r.status_code == 200: return r
        except requests.RequestException: pass
        time.sleep(1.5 * 2 ** k)
    raise RuntimeError("el servicio del IGN no responde")


def altura(x, y):
    """Metros del edificio que hay en ese punto (huso 30), 0 si ahí no hay edificio."""
    r = _pide(LIDAR, request="GetFeatureInfo", bbox=f"{x - 25},{y - 25},{x + 25},{y + 25}", width=101, height=101, i=50, j=50,
              layers="EL.GridCoverage", query_layers="EL.GridCoverage", format="image/png", info_format="application/json")
    m = re.search(r'"Altura edificio \(m\)":\s*"([\d.]+)"', r.text)
    return float(m[1]) if m else 0.


def plantas(h):
    """De metros medidos a plantas: el láser da el tejado, no la cornisa."""
    return max(1., (h - .4) / 3.25)


def puntos(g):
    """Puntos bien dentro de la planta: uno en las casas, hasta cinco en los edificios grandes."""
    n = 1 if g.area < 220 else 3 if g.area < 900 else 5
    d = g.buffer(-min(3, .28 * g.area ** .5)); d = d if not d.is_empty else g
    if n == 1: p = d.representative_point(); return [(p.x, p.y)]
    a = np.random.default_rng(int(g.area * 10)).random((400, 2)); b = d.bounds
    q = [(b[0] + u * (b[2] - b[0]), b[1] + v * (b[3] - b[1])) for u, v in a]; q = [p for p, s in zip(q, shapely.contains_xy(d, [p[0] for p in q], [p[1] for p in q])) if s]
    if not q: p = d.representative_point(); return [(p.x, p.y)]
    out = [q[0]]
    while len(out) < n: out.append(max(q, key=lambda p: min((p[0] - o[0]) ** 2 + (p[1] - o[1]) ** 2 for o in out)))
    return out


def alturas(plantas, carpeta, segundos=1e9, hilos=8):
    """{clave: geometría en huso 30} → {clave: metros}. Lo ya preguntado no se repite; si se acaba el tiempo, sigue otro día."""
    ruta = f"{carpeta}/lidar.json"; ya = json.load(open(ruta)) if os.path.exists(ruta) else {}
    falta = [k for k in plantas if k not in ya]; t0 = time.time()
    def uno(k):
        if time.time() - t0 > segundos: return k, None
        return k, [altura(*p) for p in puntos(plantas[k])]
    with cf.ThreadPoolExecutor(hilos) as ex:
        for k, v in ex.map(uno, falta):
            if v is not None: ya[k] = v
    json.dump(ya, open(ruta, "w")); print("alturas por láser", len(ya), "faltan", sum(k not in ya for k in plantas), round(time.time() - t0), "s")
    return ya


def malla(plantas, carpeta, segundos=1e9, hilos=8, paso=5):
    """Los edificios en los que el láser da alturas muy distintas se miden en cuadrícula: {clave: [lado, [[x, y, metros]…]]}, en huso 30."""
    ruta = f"{carpeta}/malla.json"; ya = json.load(open(ruta)) if os.path.exists(ruta) else {}; h = json.load(open(f"{carpeta}/lidar.json")); t0 = time.time(); todo = []
    for k, g in plantas.items():
        v = h.get(k) or [0]
        if k in ya or len(v) < 3 or max(v) - min(v) < 7 or max(v) < 10: continue
        b, l = g.bounds, max(paso, (g.area / 220) ** .5); todo.append((k, l, [(x, y) for x in np.arange(b[0] + l / 2, b[2], l) for y in np.arange(b[1] + l / 2, b[3], l) if g.contains(shapely.Point(x, y))]))
    with cf.ThreadPoolExecutor(hilos) as ex:
        for k, l, ps in todo:
            if time.time() - t0 > segundos: break
            ya[k] = [round(l, 2), [[round(x, 1), round(y, 1), m] for (x, y), m in zip(ps, ex.map(lambda p: altura(*p), ps))]]
    json.dump(ya, open(ruta, "w")); print("edificios medidos en cuadrícula", len(ya), "de", len(ya) + sum(k not in ya for k, *_ in todo)); return ya


def en_ejes(carpeta):
    """Lo de ``malla``, pasado a los ejes de la tienda."""
    import pyproj
    import tienda_plano as tp
    ruta = f"{carpeta}/malla.json"; T = pyproj.Transformer.from_crs(25830, 4326, always_xy=True); out = {}
    for k, (l, ps) in (json.load(open(ruta)) if os.path.exists(ruta) else {}).items():
        if not ps: continue
        a = np.array(ps); q = tp.local(shapely.MultiPoint(np.c_[T.transform(a[:, 0], a[:, 1])])); out[k] = [l, [(p.x, p.y, m) for p, m in zip(q.geoms, a[:, 2])]]
    return out


def partes(g, medidas):
    """Una planta y su cuadrícula de alturas → [(trozo, metros)]: la torre por un lado y los bajos comerciales por otro. ``medidas`` ya en los ejes de ``g``."""
    lado, ps = medidas; ps = [p for p in ps if g.buffer(1).contains(shapely.Point(p[0], p[1]))]; hs = sorted(p[2] for p in ps if p[2] > 2.2)
    if len(hs) < 4: return []
    cortes = [(a + b) / 2 for a, b in zip(hs, hs[1:]) if b - a > 2.4]; r = g.minimum_rotated_rectangle; c = list(r.exterior.coords); ang = np.degrees(np.arctan2(c[1][1] - c[0][1], c[1][0] - c[0][0])) if r.geom_type == "Polygon" else 0
    nivel = [0, *cortes, 1e9]; fuera, out = None, []
    for corte, sup in zip(nivel[-2::-1], nivel[:0:-1]):                      # de la torre más alta a los bajos
        celdas = [p for p in ps if corte <= p[2] < sup]
        resto = g if fuera is None else g.difference(fuera)
        if not corte: trozos = [resto]
        else:
            m = shapely.unary_union([affinity.rotate(shapely.box(x - lado * .5, y - lado * .5, x + lado * .5, y + lado * .5), ang) for x, y, _ in celdas]).buffer(lado * .35, join_style=2); trozos = []
            for q in getattr(m, "geoms", [m]):
                if q.is_empty or q.area < 2.6 * lado * lado: continue
                q = q.buffer(-lado * .35, join_style=2); e = affinity.rotate(q, -ang, origin=(0, 0)); caja = affinity.rotate(shapely.box(*e.bounds), ang, origin=(0, 0)).intersection(g)
                trozos.append((caja if q.intersection(g).area > .68 * caja.area else q.simplify(lado * .8).buffer(0)).intersection(resto))
        for t in trozos:
            for q in getattr(t, "geoms", [t]):
                q = q.buffer(-.7, join_style=2).buffer(.7, join_style=2) if q.geom_type == "Polygon" else None
                for w in getattr(q, "geoms", [q]) if q is not None else []:
                    if w.geom_type != "Polygon" or w.area < 25: continue
                    v = [p[2] for p in celdas if w.buffer(1).contains(shapely.Point(p[0], p[1]))]; v = [x for x in v if x > 2.2] or ([] if v else [min(hs)])
                    if v: out.append((shapely.Polygon(w.exterior), float(np.median(v))))
                    fuera = w if fuera is None else fuera.union(w)
    return out


def foto(carpeta, nombre, cx, cy, medio, px):
    """Un cuadrado de la foto aérea, con el centro y la mitad del lado en metros: (matriz, metros por píxel)."""
    ruta = f"{carpeta}/pnoa-{nombre}-{round(cx)}-{round(cy)}.png"          # con el centro en el nombre: si cambia, hay que bajarla otra vez
    if not os.path.exists(ruta):
        n = int(round(2 * medio / px)); k = -(-n // 2400); l = 2 * medio / k; m = n // k; im = Image.new("RGB", (m * k, m * k))
        def t(ij):
            i, j = ij; x, y = cx - medio + i * l, cy + medio - (j + 1) * l
            return ij, Image.open(io.BytesIO(_pide(PNOA, request="GetMap", layers="OI.OrthoimageCoverage", bbox=f"{x},{y},{x + l},{y + l}", width=m, height=m, format="image/jpeg").content)).convert("RGB")
        with cf.ThreadPoolExecutor(4) as ex:
            for (i, j), q in ex.map(t, [(i, j) for i in range(k) for j in range(k)]): im.paste(q, (i * m, j * m))
        im.save(ruta)
    Image.MAX_IMAGE_PIXELS = None
    a = np.asarray(Image.open(ruta).convert("RGB")); return a, 2 * medio / len(a)


def main():
    """python3 scripts/tienda_ign.py CARPETA [segundos]: las alturas de los edificios ya bajados por tienda_talavera.py."""
    import pickle, sys
    import pyproj
    T = pyproj.Transformer.from_crs(4326, 25830, always_xy=True); P = {}
    for d in pickle.load(open(f"{sys.argv[1]}/building.pkl", "rb")):
        g = d["geometry"]; g = g if hasattr(g, "geom_type") else shapely.from_wkb(g); g = shapely.transform(g, lambda a: np.c_[T.transform(a[:, 0], a[:, 1])])
        g = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
        if g.geom_type == "Polygon" and g.area > 40: P[d["id"]] = g
    c = P and np.mean([[g.centroid.x, g.centroid.y] for g in P.values()], 0)
    orden = dict(sorted(P.items(), key=lambda kv: np.hypot(kv[1].centroid.x - c[0], kv[1].centroid.y - c[1]))); s = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
    alturas(orden, sys.argv[1], s); malla({k: g for k, g in orden.items() if np.hypot(g.centroid.x - c[0], g.centroid.y - c[1]) < 2600}, sys.argv[1], s)


if __name__ == "__main__":
    main()
