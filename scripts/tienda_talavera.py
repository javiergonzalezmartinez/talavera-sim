"""Talavera entera alrededor de la tienda: unos cinco kilómetros y medio a la redonda con detalle y el relieve hasta veinticuatro.

Uso:  python3 scripts/tienda_talavera.py [carpeta de trabajo] [edición]
Requisitos: los de tienda_plano.py y además scipy, numpy, pillow y rasterio. La carpeta (por omisión, /tmp/cat) guarda lo bajado.

Escribe ``docs/tienda/js/talavera.js`` (edificios, calles, árboles, agua, relieve y nombres, en un solo bloque comprimido) y las fotos de
satélite ``docs/tienda/img/talavera-*.jpg``. Solo se cargan al salir de la plaza.

De dónde sale cada cosa:
  · Plantas y número de plantas de los edificios, calles, puentes y nombres: Overture Maps, que junta OpenStreetMap (ODbL) y el
    Instituto Geográfico Nacional (CC BY 4.0).
  · Color del suelo y de los tejados: Copernicus Sentinel-2, 27 de abril de 2026, 10 metros por píxel.
  · Árboles: mapa de alturas de Meta y World Resources Institute, 1,2 metros por píxel (CC BY 4.0).
  · Relieve: Terrain Tiles de AWS (SRTM y otros).
Lo que no trae el mapa se supone, y aquí se ve cómo: las plantas de los edificios
que no las traen se estiman con el modelo de superficie de Copernicus (tienda_alturas.py).
"""
from __future__ import annotations

import base64
import collections
import concurrent.futures as cf
import io
import json
import math
import os
import pickle
import re
import sys
import zlib

import numpy as np
import requests
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely import wkb

import tienda_alturas as th
import tienda_ciudad as tc
import tienda_ign as ig
import tienda_plano as tp

CAJA = (-4.9050, -4.7550, 39.9080, 40.0200)
JS, IMG = "docs/tienda/js/talavera.js", "docs/tienda/img/"
TEMAS = {"building": "buildings/type=building", "land": "base/type=land", "segment": "transportation/type=segment", "water": "base/type=water",
         "land_use": "base/type=land_use", "infrastructure": "base/type=infrastructure", "place": "places/type=place"}
S2 = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/30/T/UK/2026/4/S2A_30TUK_20260427_1_L2A/TCI.tif"
COPAS = "https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/033111003.tif"
UTM = (343490, 4425070)                            # el centro de la foto, en el huso 30
TESELAS = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/"
NOPUENTE = ("Puente de Santa Catalina", "Puente de la Reina Sofía")       # ya están hechos en ciudad.js
CLASE = {"motorway": 7, "trunk": 6, "primary": 5, "secondary": 4, "tertiary": 3, "residential": 2, "living_street": 2, "unclassified": 2,
         "service": 1, "pedestrian": 1, "track": 0, "footway": 0, "path": 0, "cycleway": 0, "bridleway": 0, "unknown": 1}
R, PASO, LADO = 7200, 48, 301                     # la malla fina del relieve: ±7,2 km cada 48 metros
RL, PASOL, LADOL = 24000, 400, 121                # la de lejos
LETRAS = shapely.box(-127, -393, -97, -368)          # delante de las letras de la Ronda del Cañillo no se pone nada
ARCA, RA = (-5020, 1290), 760                      # Prado del Arca, en Pepino, con su propia foto aérea de detalle
RC = 1640                                         # hasta dónde llega la foto aérea de más detalle
_O, _A, _B = [np.array(tp.local(shapely.Point(tp.LON + a, tp.LAT + b)).coords[0]) for a, b in ((0, 0), (.01, 0), (0, .01))]
GIRO = np.c_[_A - _O, _B - _O] / .01              # grados → ejes de la tienda, que van girados con la plaza
ORIG = np.linalg.inv(GIRO)


def a_escena(lo, la):
    lo, la = np.asarray(lo) - tp.LON, np.asarray(la) - tp.LAT
    return GIRO[0, 0] * lo + GIRO[0, 1] * la + _O[0], GIRO[1, 0] * lo + GIRO[1, 1] * la + _O[1]


def a_grados(x, z):
    x, z = np.asarray(x) - _O[0], np.asarray(z) - _O[1]
    return ORIG[0, 0] * x + ORIG[0, 1] * z + tp.LON, ORIG[1, 0] * x + ORIG[1, 1] * z + tp.LAT


class Flujo:
    """Enteros de largo variable, con el signo en el último bit."""
    def __init__(self): self.b = bytearray()
    def u(self, n):
        n = int(n)
        while n > 127:
            self.b.append(n & 127 | 128); n >>= 7
        self.b.append(n)
    def s(self, n): n = int(n); self.u(n * 2 if n >= 0 else -n * 2 - 1)
    def puntos(self, ps, a=(0, 0)):
        for x, y in ps:
            b = (round(x * 10), round(y * 10)); self.s(b[0] - a[0]); self.s(b[1] - a[1]); a = b
        return a


def guardado(ruta, hace):
    if not os.path.exists(ruta):
        v = hace()
        with open(ruta, "wb") as f:
            pickle.dump(v, f)
    with open(ruta, "rb") as f:
        return pickle.load(f)


def archivo(ruta, hace):
    if not os.path.exists(ruta): np.savez_compressed(ruta, **hace())
    return np.load(ruta)


def relieve(carpeta):
    """El relieve real en metros sobre el mar: función (x, z) de la escena."""
    def pixel(lo, la, z): return (lo + 180) / 360 * 2 ** z, (1 - np.arcsinh(np.tan(np.radians(la))) / math.pi) / 2 * 2 ** z
    def tesela(z, x, y):
        a = np.asarray(Image.open(io.BytesIO(requests.get(f"{TESELAS}{z}/{x}/{y}.png", timeout=60).content)).convert("RGB")).astype(float)
        return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    def hace():
        out = {}
        for z, w, s, e, n in ((13, -4.935, 39.885, -4.725, 40.035), (10, -5.15, 39.72, -4.51, 40.2)):
            (x0, y1), (x1, y0) = pixel(w, s, z), pixel(e, n, z)
            X, Y = range(int(x0), int(x1) + 1), range(int(y0), int(y1) + 1)
            with cf.ThreadPoolExecutor(16) as ex:
                r = {(i, j): ex.submit(tesela, z, i, j) for i in X for j in Y}
            out[z] = (np.block([[r[i, j].result() for i in X] for j in Y]), X[0], Y[0])
        return out
    d = guardado(f"{carpeta}/relieve.pkl", hace)
    d[13] = (ndimage.gaussian_filter(ndimage.median_filter(d[13][0], 7), 2.5), *d[13][1:])
    def h(x, z, zoom=13):
        a, ox, oy = d[zoom]
        px, py = pixel(*a_grados(x, z), zoom)
        return ndimage.map_coordinates(a, [(py - oy) * 256 - .5, (px - ox) * 256 - .5], order=1, mode="nearest")
    return h


def satelite(carpeta):
    """La foto de Sentinel-2: cerca, 10 m por píxel; lejos, 40."""
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open("/vsicurl/" + S2) as r:
        v = lambda d: from_bounds(UTM[0] - d, UTM[1] - d, UTM[0] + d, UTM[1] + d, r.transform)
        return {"cerca": r.read(window=v(7200)), "lejos": r.read(window=v(24000), boundless=True, out_shape=(3, 1200, 1200))}


def copas(carpeta):
    """Alturas de los árboles en metros, y la caja en Web Mercator."""
    import rasterio
    from rasterio.windows import from_bounds
    mx, my = lambda lo: lo * 20037508.34 / 180, lambda la: math.log(math.tan((90 + la) * math.pi / 360)) / math.pi * 20037508.34
    with rasterio.open("/vsicurl/" + COPAS) as r:
        b = (mx(-4.886), my(39.918), mx(-4.766), my(40.014)); return {"a": r.read(1, window=from_bounds(*b, r.transform)), "b": np.array(b)}


def unico(d, s=None):
    """1 si solo se circula en el sentido en que está dibujada, -1 si es al revés y 0 si va en los dos. ``s``: en qué punto, de 0 a 1."""
    for r in d.get("access_restrictions") or []:
        if r.get("between") and (s is None or not r["between"][0] <= s <= r["between"][1]): continue
        w = r.get("when") or {}
        if r.get("access_type") == "denied" and w.get("heading") and not (w.get("mode") or w.get("vehicle") or w.get("using") or w.get("during")):
            return 1 if w["heading"] == "backward" else -1
    return 0


def anchuras(vias, casas, tope=14):
    """Lo que hay libre a cada lado de una calle hasta las fachadas (mediana de varios cortes): [(izquierda, derecha)]. Sin casas, el tope."""
    t, rayos, de = shapely.STRtree(casas), [], []
    for i, (l, k) in enumerate(vias):
        if k > 5: continue
        n = max(3, min(24, int(l.length / 7)))
        for j in range(n):
            s = (j + .5) / n * l.length; a, b = l.interpolate(max(0, s - .4)).coords[0], l.interpolate(min(l.length, s + .4)).coords[0]; d = math.dist(a, b) or 1; nx, nz = (b[1] - a[1]) / d, -(b[0] - a[0]) / d; c = l.interpolate(s).coords[0]
            for la in (0, 1): g = 1 if la else -1; rayos.append([c, (c[0] + nx * tope * g, c[1] + nz * tope * g)]); de.append((i, la))
    R_ = shapely.linestrings(np.array(rayos)); ii, jj = t.query(R_, predicate="intersects"); dist = np.full(len(rayos), float(tope)); q = shapely.distance(shapely.points([rayos[i][0] for i in ii]), shapely.intersection(R_[ii], np.array(casas, object)[jj])); np.minimum.at(dist, ii, q)
    out = [[[], []] for _ in vias]
    for (i, la), v in zip(de, dist): out[i][la].append(v)
    return [tuple(float(np.percentile(x, 45)) if x else tope for x in o) for o in out]


def main() -> None:
    os.environ.update(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR")
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "/tmp/cat"
    ed = sys.argv[2] if len(sys.argv) > 2 else "2026-12-16.0"
    os.makedirs(carpeta, exist_ok=True); os.makedirs(IMG, exist_ok=True)
    tp.CAJA = CAJA
    T = {k: guardado(f"{carpeta}/{k}.pkl", lambda v=v: tp.baja(ed, v)) for k, v in TEMAS.items()}
    def mueve(d):
        g = d["geometry"]
        return tp.local(shapely.make_valid(g if hasattr(g, "geom_type") else wkb.loads(g)))
    nombre = lambda d: (d.get("names") or {}).get("primary")
    G = {k: [(d, mueve(d)) for d in v] for k, v in T.items()}
    centro = shapely.Point(0, 0)
    zona = shapely.unary_union([tp.local(shapely.LineString(c)).buffer(105) for c in tc.CAMINOS] + [centro.buffer(210)])
    shapely.prepare(zona); nucleo = shapely.Point(0, -20).buffer(96)      # la plaza y su contorno ya están puestos, con más detalle
    polis = lambda g: [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and not x.is_empty]
    nombres, indice = [], {}
    def nom(n):
        if not n: return 0
        if n not in indice: nombres.append(n); indice[n] = len(nombres)
        return indice[n]

    # ---------------------------------------------------------------- agua y relieve
    rios = [(d, g) for d, g0 in G["water"] if d.get("class") == "river" for g in polis(g0) if g.area > 400]
    lagos = [(d, g) for d, g0 in G["water"] if d.get("class") in ("water", "reservoir", "lake", "pond", "basin", "wastewater", "swimming_pool") for g in polis(g0) if g.area > 30 and g.representative_point().distance(centro) < 6500]
    lagos = [(d, g) for d, g in lagos if not g.representative_point().within(zona) and (g.area > 40 or d["class"] != "swimming_pool")]
    rio = shapely.unary_union([g for _, g in rios]).buffer(0)
    alt = relieve(carpeta)
    ps = np.array([(a.x, a.y) for g in polis(rio) for i in range(0, int(g.length), 60) for a in [g.exterior.interpolate(i)]])
    A = np.c_[np.ones(len(ps)), ps]; e = alt(ps[:, 0], ps[:, 1])
    for _ in range(4):                          # el plano que sigue a la lámina del río
        c = np.linalg.lstsq(A, e, rcond=None)[0]; k = np.abs(e - A @ c) < 2.5; A, e = A[k], e[k]
    print("lámina del río:", c)
    def sobre(x, z, zoom=13):
        d = np.hypot(x, z); f = np.minimum(1, 7000 / np.maximum(d, 1))
        h = alt(x, z, zoom) - (c[0] + c[1] * x * f + c[2] * z * f)
        b = -.9 + .05 * np.clip(h, 0, 18); return np.where(h > 18, b + (h - 18) * np.clip((h - 18) / 8, 0, 1), b)
    def rejilla(r, n, zoom):
        v = np.linspace(-r, r, n); X, Z = np.meshgrid(v, v); H = sobre(X, Z, zoom)
        D = np.hypot(X, Z + 100); w = np.clip((D - 1050) / 700, 0, 1); w = w * w * (3 - 2 * w)
        return X, Z, H * w - .12 * (1 - w)
    X, Z, H = rejilla(R, LADO, 13); _, _, HL = rejilla(RL, LADOL, 10)
    lam = []
    for d, g in lagos:                          # cada lago, a la altura de su orilla más baja
        if d["class"] == "swimming_pool": lam.append(None); continue
        b = g.bounds; i0, i1 = [int((v + R) // PASO) for v in (b[0] - 60, b[2] + 60)]; j0, j1 = [int((v + R) // PASO) for v in (b[1] - 60, b[3] + 60)]
        m = np.zeros_like(H, bool); i0, j0 = max(i0, 0), max(j0, 0); m[j0:j1 + 2, i0:i1 + 2] = shapely.contains_xy(g.buffer(45), X[j0:j1 + 2, i0:i1 + 2], Z[j0:j1 + 2, i0:i1 + 2])
        y = float(np.percentile(H[m], 15)) if m.any() else float(ndimage.map_coordinates(H, [[(g.centroid.y + R) / PASO], [(g.centroid.x + R) / PASO]], order=1)[0])
        if math.hypot(g.centroid.x, g.centroid.y) > 1000: H[m] = y
        lam.append(y)
    Hd = np.round(H * 10).astype(int); HLd = np.round(HL * 2).astype(int)
    def suelo(x, z): return float(ndimage.map_coordinates(Hd / 10, [[(z + R) / PASO], [(x + R) / PASO]], order=1, mode="nearest")[0])
    f = Flujo(); f.u(LADO); f.u(PASO); f.u(LADOL); f.u(PASOL)
    for M in (Hd, HLd):
        for fila in range(len(M)):
            a = 0 if fila == 0 else M[fila - 1]; d = M[fila] - a; ant = 0
            for v in d: f.s(v - ant); ant = v
    bloque = {"relieve": f}
    print("relieve", H.min().round(1), H.max().round(1), HL.max().round(1), "plaza", suelo(0, 0))
    f = bloque["agua"] = Flujo(); aguas = [(g.simplify(2), -2.6, 0, nombre(d)) for d, g in rios] + [(g.simplify(.6), y, 2 if d["class"] == "swimming_pool" else 1, nombre(d)) for (d, g), y in zip(lagos, lam)]
    aguas = [(p, y, k, n) for g, y, k, n in aguas for p in polis(g)]; f.u(len(aguas))
    for g, y, k, n in aguas:
        f.u(k); f.u(nom(n)); f.s(round((y if y is not None else suelo(g.centroid.x, g.centroid.y)) * 10)); g = shapely.geometry.polygon.orient(g); rs = [g.exterior] + [i for i in g.interiors if shapely.Polygon(i).area > 300]; f.u(len(rs)); a = (0, 0)
        for r in rs: ps = list(r.coords)[:-1]; f.u(len(ps)); a = f.puntos(ps, a)
    print("agua", len(aguas), len(f.b))

    # ---------------------------------------------------------------- satélite
    sat = archivo(f"{carpeta}/sat.npz", lambda: satelite(carpeta)); cer, lej = sat["cerca"], sat["lejos"]
    import rasterio.warp as rw
    def foto(a, medio, px, r, n):               # del huso 30 a los ejes de la tienda
        v = (np.arange(n) + .5) / n * 2 * r - r; XX, ZZ = np.meshgrid(v, v)
        E, N = rw.transform("EPSG:4326", "EPSG:32630", *[v.ravel() for v in a_grados(XX, ZZ)])
        u = (np.array(E) - UTM[0]) / px + medio - .5; w = (UTM[1] - np.array(N)) / px + medio - .5
        return np.stack([ndimage.map_coordinates(c.astype(float), [w, u], order=1, mode="nearest").reshape(n, n) for c in a], -1)
    (S2, FL) = foto(cer, 720, 10, R, 1440), foto(lej, 600, 40, RL, 1024); E0, N0 = (v[0] for v in rw.transform("EPSG:4326", "EPSG:25830", *[[float(v)] for v in a_grados(0, 0)]))
    def aerea(nombre, medio, px, r, n, ce=(0., 0.)):         # la foto aérea del PNOA, girada a los ejes de la tienda
        Ec, Nc = (v[0] for v in rw.transform("EPSG:4326", "EPSG:25830", *[[float(v)] for v in a_grados(*ce)])); a, q = ig.foto(carpeta, nombre, Ec, Nc, medio, px); v = (np.arange(n) + .5) / n * 2 * r - r; out = np.zeros((n, n, 3), np.uint8); m = len(a) / 2; (x1, x2), (y1, y2) = [np.array(c) - o for c, o in zip(rw.transform("EPSG:4326", "EPSG:25830", *a_grados(np.array([1000., 0]), np.array([0, 1000.]))), (E0, N0))]
        for j in range(0, n, 512):
            XX, ZZ = np.meshgrid(v, v[j:j + 512]); u, w = (XX * x1 + ZZ * x2) / 1000 / q + m - .5, m - (XX * y1 + ZZ * y2) / 1000 / q - .5
            for c in range(3): out[j:j + 512, :, c] = ndimage.map_coordinates(a[..., c], [w, u], order=1, mode="nearest")
        return out
    FA = aerea("arca", 1100, .5, RA, 2048, ARCA); FC, FX = aerea("centro", 2360, .8, RC, 4096), aerea("cerca", 10250, 3.5, R, 4096); F = np.asarray(Image.fromarray(FX).resize((1440, 1440), Image.BOX)).astype(float)
    S2 = np.asarray(S2).astype(float); gana = [((S2[..., c].std() / F[..., c].std()) * .5 + .5, F[..., c].mean(), S2[..., c].mean()) for c in range(3)]; iguala = lambda a: np.stack([np.clip((a[..., c].astype(np.float32) - m) * g + n, 0, 255).astype(np.uint8) for c, (g, m, n) in enumerate(gana)], -1)   # mismo tono que la de satélite, que sigue más allá
    FC, FX, FA, F = iguala(FC), iguala(FX), iguala(FA), iguala(F).astype(float)

    def tono(p, n=14):                          # el color que se ve en la foto dentro de una planta, con la foto más fina que la cubra
        b = p.bounds; A, r, cx, cz = (FC, RC, 0, 0) if max(map(abs, b)) < RC - 5 else (FA, RA, *ARCA) if max(abs(b[0] - ARCA[0]), abs(b[2] - ARCA[0]), abs(b[1] - ARCA[1]), abs(b[3] - ARCA[1])) < RA - 5 else (FX, R, 0, 0)
        xx, zz = np.meshgrid(np.linspace(b[0], b[2], n + 2)[1:-1], np.linspace(b[1], b[3], n + 2)[1:-1]); q = shapely.contains_xy(p, xx, zz)
        if not q.any(): xx, zz, q = np.array([p.centroid.x]), np.array([p.centroid.y]), np.array([True])
        return np.median(A[np.clip((zz[q] - cz + r) / (2 * r) * len(A), 0, len(A) - 1).astype(int), np.clip((xx[q] - cx + r) / (2 * r) * len(A), 0, len(A) - 1).astype(int)].astype(float), 0)

    # ---------------------------------------------------------------- edificios
    usos = [(d.get("class"), g) for d, g in G["land_use"] if g.geom_type in ("Polygon", "MultiPolygon")]
    ind = [g for k, g in usos if k in ("industrial", "works", "commercial", "depot", "warehouse")]; arb_i = shapely.STRtree(ind)
    casas = []; muralla = shapely.unary_union([g.buffer(1) for d, g in G["infrastructure"] if d.get("class") == "city_wall"]); shapely.prepare(muralla)
    for d, g0 in G["building"]:
        if nombre(d) in tc.HITOS or nombre(d) == "Monumento a la Virgen de Guadalupe": continue
        for g in polis(g0):
            if g.area < 14 or max(map(abs, g.bounds)) > 7000 or g.intersects(zona) or d.get("is_underground"): continue
            if g.intersection(muralla).area > .35 * g.area: continue      # la muralla, que el IGN también cuenta como edificio
            casas.append([d, g])
    ruta = f"{carpeta}/lidar.json"; crudo = json.load(open(ruta)) if os.path.exists(ruta) else {};      # lo escribe tienda_ign.py
    nada = lambda d, g: not d.get("num_floors") and not d.get("class") and not nombre(d) and g.area > 40 and max(crudo.get(d["id"]) or [9]) == 0 and g.centroid.distance(centro) < RC      # en el plano, pero el láser no encuentra ahí ningún edificio: ruinas y solares
    mallas, trozos_ = ig.en_ejes(carpeta), {}; sueltas = []
    for c in casas:                      # un solo edificio en el plano puede ser una torre y unos bajos
        q = ig.partes(c[1], mallas[c[0]["id"]]) if c[0]["id"] in mallas and not c[0].get("class") in ("church", "chapel", "temple", "monastery") else []
        if len(q) > 1: trozos_[c[0]["id"]] = len(q)
        sueltas += [[{**{k: v for k, v in c[0].items() if k not in ("num_floors", "height")}, "id": f"{c[0]['id']}#{i}", "metros": h}, g] for i, (g, h) in enumerate(q)] if len(q) > 1 else [c]
    casas = sueltas; print("edificios partidos", len(trozos_), "en", sum(trozos_.values()))
    C = np.array([g.centroid.coords[0] for _, g in casas]); areas = np.array([g.area for _, g in casas])
    pl = np.array([d.get("num_floors") or (round((d["height"] - .9) / 3) if (d.get("height") or 0) > 3.2 and d.get("sources") and "Geogr" not in str(d["sources"][0].get("dataset")) else 0) for d, _ in casas]); sabe = pl > 0
    fab = np.array([len(arb_i.query(shapely.Point(*c), predicate="within")) > 0 for c in C]); mide = th.estimador(T["building"], carpeta); lo, la = a_grados(C[:, 0], C[:, 1]); supuestas = int((~sabe).sum())
    queda = [not nada(d, g) for d, g in casas]; print("solares y ruinas", queda.count(False)); casas = [c for c, q in zip(casas, queda) if q]; C, areas, pl, sabe, fab, lo, la = [v[np.array(queda)] for v in (C, areas, pl, sabe, fab, np.asarray(lo), np.asarray(la))]
    laser = {k: float(np.median(v)) for k, v in crudo.items() if v and np.median(v) > 2}      # lo escribe tienda_ign.py
    hl = np.array([d.get("metros") or laser.get(d["id"], 0) for d, _ in casas])
    for i in np.where(~sabe)[0]:
        n = th.redondea(ig.plantas(hl[i]) if hl[i] else mide(lo[i], la[i]), areas[i], casas[i][0].get("class"), nombre(casas[i][0])); pl[i] = min(2, n) if not hl[i] and (fab[i] or areas[i] > 2500) and not casas[i][0].get("class") in ("residential", "apartments", "hospital") else n
    lugares = []
    for d, g in G["place"]:
        n, k = nombre(d), ((d.get("categories") or {}).get("primary") or "") if isinstance(d.get("categories"), dict) else ""
        if n and (d.get("confidence") or 0) >= .55 and len(n) < 42: lugares.append((g.x, g.y, n, k))
    arb_e = shapely.STRtree([g for _, g in casas]); tienda = set()
    FUERA = re.compile("park|school|industr|farm|real_estate|professional|lawyer|landmark|contractor|storage")
    for x, z, n, k in lugares:
        if not FUERA.search(k):
            j = arb_e.query_nearest(shapely.Point(x, z), max_distance=9); tienda.update(j.tolist())
    IGL, PUB = ("church", "chapel", "temple", "monastery", "mosque"), ("school", "university", "hospital", "public", "civic", "government", "college", "sports_hall", "sports_centre", "stadium", "kindergarten", "train_station")
    tipo = []
    for i, (d, g) in enumerate(casas):
        k, n = d.get("class") or "", pl[i]
        lleno = g.area / max(1, g.minimum_rotated_rectangle.area)
        t = 3 if k in IGL else 5 if k in PUB else 7 if k in ("roof", "carport", "canopy") or k == "shelter" else 8 if k in ("greenhouse", "glasshouse") else 2 if (fab[i] or k in ("industrial", "warehouse", "factory", "hangar", "barn", "cowshed", "farm_auxiliary", "stable", "sty")) and n <= 3 and g.area > 90 or n == 1 and g.area > 420 and not (min(tono(g)) < 150 and tono(g)[0] > tono(g)[1] * 1.14) else 5 if n == 1 and g.area > 420 else 6 if k in ("supermarket", "retail", "commercial") and g.area > 700 and n <= 3 else 4 if g.area < 40 and n <= 1 else 1 if n <= 3 and g.area < 420 and lleno > .62 else 0
        tipo.append(t)
    orden = sorted(range(len(casas)), key=lambda i: (int((C[i][0] + 9000) // 400), int((C[i][1] + 9000) // 400)))
    f = bloque["casas"] = Flujo(); f.u(len(orden)); a = (0, 0); vistos = 0
    for i in orden:
        d, g = casas[i]; t, n = tipo[i], int(pl[i]); s = g.simplify(.5 if np.hypot(*C[i]) < 2600 else .9); s = s if s.geom_type == "Polygon" and not s.is_empty else g
        ps = tc.sin_patio(s)
        alto = (hl[i] - (.9 if t == 1 else .3) if hl[i] > 2.6 and (not sabe[i] or .6 < hl[i] / (n * 3.3) < 1.7) else 0) or (d["height"] if (d.get("height") or 0) > max(2.6, n * 2.5) else 0) or {2: max(6.2, n * 3.6 + 1.5), 6: max(7, n * 4.5), 7: 4.6, 4: 2.7, 8: 3.4, 3: max(9, n * 3.4)}.get(t, n * 3.02 + .9)
        col = tono(g)
        f.u(t | (16 if i in tienda else 0) | (32 if sabe[i] else 0)); f.u(min(60, n)); f.u(round(alto * 10)); f.u(nom(nombre(d))); q5 = np.clip(col / 8, 0, 31).astype(int); f.b += bytes([int(v) for v in q5]); f.u(len(ps)); a = f.puntos(ps, a)
    print("edificios", len(casas), "con plantas", int(sabe.sum()), "supuestas", supuestas, collections.Counter(tipo), "con tienda", len(tienda), len(f.b))

    # ---------------------------------------------------------------- calles, con sus puentes
    vias = []
    for d, g in G["segment"]:
        if d.get("subtype") not in ("road", "rail") or nombre(d) in NOPUENTE or d.get("class") == "steps": continue
        k = 8 if d["subtype"] == "rail" else CLASE.get(d.get("class"), 1); ls = list(g.coords) if g.geom_type == "LineString" else None
        if not ls or g.length < 4 or max(map(abs, g.bounds)) > 7100: continue
        fl = d.get("road_flags") or []; pu = [tuple(v.get("between") or (0, 1)) for v in fl if "is_bridge" in (v.get("values") or [])] + [tuple(v.get("between") or (0, 1)) for v in (d.get("rail_flags") or []) if "is_bridge" in (v.get("values") or [])]
        if any("is_tunnel" in (v.get("values") or []) for v in fl) and k < 3: continue
        L = g.length; corte = sorted({0., L, *[x * L for b in pu for x in b], *[g.project(shapely.Point(p)) for p in ls]})
        if pu or k >= 2: corte = sorted({*corte, *[a + (b - a) * j / n for a, b in zip(corte, corte[1:]) for n in [int((b - a) // 45) + 1] for j in range(1, n)]})
        vias.append({"d": d, "k": k, "s": corte, "p": [g.interpolate(x).coords[0] for x in corte], "pu": [(b[0] * L, b[1] * L) for b in pu], "L": L, "enl": any("is_link" in (v.get("values") or []) or "is_roundabout" in (v.get("values") or []) for v in fl)})
    red = collections.defaultdict(list); cl = lambda p: (round(p[0] * 2), round(p[1] * 2))
    for i, v in enumerate(vias):
        for j, p in enumerate(v["p"]): red[cl(p)].append((i, j))
    alza = {}; cola = []; shapely.prepare(rio); hypo = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
    extremo = collections.Counter(); punta = {}  # los cabos de cada puente sobre el río: donde solo llega un trozo con tablero
    for v in vias:
        for a, b in v["pu"]:
            for s in (a, b):
                q = shapely.LineString(v["p"]).interpolate(s).coords[0]; extremo[cl(q)] += 1; punta[cl(q)] = q
    cabos = [q for k, q in punta.items() if extremo[k] == 1 and rio.distance(shapely.Point(q)) < 400 and not rio.contains(shapely.Point(q))]
    for i, v in enumerate(vias):
        for a, b in v["pu"]:
            m = shapely.LineString([p for p, s in zip(v["p"], v["s"]) if a - .1 <= s <= b + .1] * (1 if b - a > .5 else 2)) if b - a > .5 else None
            if m is None or m.length < 2: continue
            if (v["d"].get("class") in ("track", "footway", "path", "cycleway", "service") and m.length < 25): continue
            agua = m.intersects(rio); tope = (7 if v["k"] >= 5 else 2.5) if agua else 6.2 if m.length > 12 else .5
            for p, s in zip(v["p"], v["s"]):
                up = min(tope, 1.2 + .05 * min(hypo(p, e) for e in cabos)) if agua and cabos else tope
                if a - .1 <= s <= b + .1 and alza.get(cl(p), 0) < up: alza[cl(p)] = up; cola.append(cl(p))
    while cola:                                 # las rampas: se baja al 5 % por toda la red hasta tocar el suelo
        c0 = cola.pop(0)
        for i, j in red[c0]:
            v = vias[i]
            for o in (j - 1, j + 1):
                if 0 <= o < len(v["p"]):
                    y = alza[c0] - abs(v["s"][o] - v["s"][j]) * .05; kk = cl(v["p"][o])
                    if y > .15 and y > alza.get(kk, 0) + .02: alza[kk] = y; cola.append(kk)
    f = bloque["vias"] = Flujo(); buenas = []; largo = 0
    for v in vias:
        l = shapely.LineString(v["p"])
        trozos = [(0, v["L"])]; cambia = sorted({0., *[x * v["L"] for r in v["d"].get("access_restrictions") or [] if r.get("between") and (r.get("when") or {}).get("heading") for x in r["between"]], v["L"]})
        if len(cambia) > 2: trozos = [(a, b) for a, b in zip(cambia, cambia[1:]) if b - a > 1]      # la calle que es de un solo sentido solo en un tramo
        if l.intersects(nucleo):
            r = l.difference(nucleo); trozos = [(l.project(shapely.Point(x.coords[0])), l.project(shapely.Point(x.coords[-1]))) for x in getattr(r, "geoms", [r]) if x.geom_type == "LineString" and x.length > 6]
        for a, b in trozos:
            ss = sorted({a, b, *[s for s in v["s"] if a < s < b]}); ps = [l.interpolate(s).coords[0] for s in ss]; ys = [suelo(*p) if (w := alza.get(cl(p), 0)) == 0 else max(suelo(*p), -.4) + w for p in ps]; hay = any(alza.get(cl(p), 0) > 0 for p in ps)
            if not hay and len(ps) > 2:         # lo llano, con menos puntos
                q = shapely.LineString(ps).simplify(.5).coords; ps = list(q); ys = None
            puente = [any(x - .1 <= s <= y + .1 for x, y in v["pu"]) for s in ss] if hay else None; buenas.append(({**v, "uno": unico(v["d"], (a + b) / 2 / v["L"])}, ps, ys if hay else None, puente)); largo += b - a
    libre = anchuras([(shapely.LineString(ps), v["k"]) for v, ps, _, _ in buenas], [g for _, g in G["building"] if g.area > 12])
    def clara(ps):                              # en la foto, la calzada es de arena, tierra o losa, no de asfalto
        l = shapely.LineString(ps); q = np.array([l.interpolate(s).coords[0] for s in np.arange(2, l.length - 1, 2.5)] or [(9e3, 9e3)])
        if np.abs(q).max() > RC - 2: return False
        c = np.median(FC[((q[:, 1] + RC) / (2 * RC) * len(FC)).astype(int), ((q[:, 0] + RC) / (2 * RC) * len(FC)).astype(int)].astype(float), 0); return bool(c[0] > c[1] + 8 and c.sum() > 335)
    f.u(len(buenas)); a = (0, 0); nc = 0; anchas = collections.Counter()
    for (v, ps, ys, pu), (di, dd) in zip(buenas, libre):
        n = nombre(v["d"]); sup = (v["d"].get("road_surface") or [{}])[0].get("value"); uno = v["uno"]; anda = v["d"].get("class") == "pedestrian"
        if uno < 0: ps = ps[::-1]; ys = ys and ys[::-1]; pu = pu and pu[::-1]; di, dd = dd, di
        f.u((9 if anda else v["k"]) | (16 if ys else 0) | (32 if v["enl"] else 0) | (64 if sup in ("dirt", "gravel", "unpaved") else 0) | (128 if uno else 0) | (256 if shapely.LineString(ps).interpolate(.5, normalized=True).within(zona) else 0) | (512 if (cl_ := v["k"] in (1, 2) and not ys and clara(ps)) else 0)); nc += bool(cl_); f.u(round(di * 10)); f.u(round(dd * 10)); anchas[v["k"], min(15, round(di + dd))] += 1; f.u(nom(n)); f.u(len(ps)); a = f.puntos(ps, a)
        if ys:
            for y, x in zip(ys, pu): f.s(round(y * 10)); f.u(int(x))
    print("vías", len(buenas), round(largo / 1000), "km", "claras", nc, "levantadas", len(alza), len(f.b))

    # ---------------------------------------------------------------- lo urbano, para el pavimento
    macizo = shapely.unary_union([g.buffer(16, 2) for _, g in casas if math.hypot(g.centroid.x, g.centroid.y) < 6800]); im = Image.new("L", (1440, 1440)); dr = ImageDraw.Draw(im); px = lambda r: [((x + R) / 10, (z + R) / 10) for x, z in r.coords]
    for p in polis(macizo):
        if p.area > 9000:
            dr.polygon(px(p.exterior), fill=255)
            for h in p.interiors: dr.polygon(px(h), fill=0)
    for d, g0 in G["land_use"]:
        if d.get("class") in ("park", "grass", "village_green", "garden", "golf_course", "cemetery", "playground", "pitch") and g0.geom_type in ("Polygon", "MultiPolygon"):
            for p in polis(g0): dr.polygon(px(p.exterior), fill=0)
    im = np.asarray(im).astype(float); im = ndimage.gaussian_filter(im, .9)

    # ---------------------------------------------------------------- parques, campos de deporte y demás manchas
    CAPA = {"park": 1, "grass": 1, "village_green": 1, "garden": 1, "golf_course": 1, "recreation_ground": 1, "pitch": 2, "stadium": 0, "track": 3, "playground": 4, "parking": 5, "plaza": 6, "pedestrian": 6, "cemetery": 7, "school": 0}
    manchas = []
    for d, g0 in G["land_use"] + [(d, g) for d, g in G["infrastructure"] if d.get("class") == "parking"]:
        k = CAPA.get(d.get("class"), 0)
        if k and g0.geom_type in ("Polygon", "MultiPolygon"):
            for p in polis(g0):
                if p.area > 60 and p.area < 400000 and not p.representative_point().within(nucleo) and p.representative_point().distance(centro) < 6000: manchas.append((k, p.simplify(.8), nombre(d)))
    def seria(k, p):                            # la foto dice si lo pintado en el mapa está ahí: ni césped donde hay arena ni asfalto donde hay jardín
        b = p.bounds
        if k not in (1, 2, 5) or max(map(abs, b)) > RC - 5 or p.area < (2500 if k == 2 else 300): return True
        xx, zz = np.meshgrid(np.linspace(b[0], b[2], 24), np.linspace(b[1], b[3], 24)); q = shapely.contains_xy(p, xx, zz); c = np.median(FC[((zz[q] + RC) / (2 * RC) * len(FC)).astype(int), ((xx[q] + RC) / (2 * RC) * len(FC)).astype(int)].astype(float), 0) if q.any() else np.zeros(3)
        return c[1] > c[0] + 1 if k == 1 else not (c[0] > c[1] + 8 and c.sum() > 420) if k == 2 else c.sum() < 330
    n0 = len(manchas); manchas = [m for m in manchas if seria(m[0], m[1]) and m[2] != "Aparcamiento Castilla-La Mancha"]; print("manchas que la foto desmiente", n0 - len(manchas))      # ese aparcamiento es subterráneo, bajo los jardines
    def color(p):                               # de qué color es el suelo de una pista, según la foto: azul, rojo, verde o duro (cemento, arena)
        r_, g_, b_ = tono(p, 24)
        return "azul" if b_ > r_ + 6 else "rojo" if r_ > g_ * 1.24 and b_ > g_ * .62 else "verde" if g_ > r_ + 1 else "duro"
    patios = shapely.STRtree([shapely.Polygon(i) for _, g0 in G["building"] for g in polis(g0) for i in g.interiors])
    manchas = [(k, p, color(p) if k == 2 else n) for k, p, n in manchas]; manchas = [m for m in manchas if not (m[0] == 2 and m[2] == "verde" and m[1].area < 2600 and len(patios.query(m[1].representative_point(), predicate="within")))]      # un claustro con jardín no es un campo
    print("pistas", [(round(x[0].x), round(x[0].y), *np.round(x[1]).astype(int)) for x in [(p.centroid, tono(p, 24)) for k, p, n in manchas if k == 2 and n != "verde"]][:60], collections.Counter(n for k, _, n in manchas if k == 2))
    manchas = [(k, x, n) for k, p, n in manchas for x in polis(p.difference(nucleo))]; f = bloque["manchas"] = Flujo(); f.u(len(manchas)); a = (0, 0)
    for k, p, n in manchas: ps = list(shapely.geometry.polygon.orient(p).exterior.coords)[:-1]; f.u(k); f.u(nom(n)); f.u(len(ps)); a = f.puntos(ps, a)
    print("manchas", collections.Counter(k for k, _, _ in manchas), len(f.b))

    # ---------------------------------------------------------------- árboles: los máximos del mapa de alturas
    c = archivo(f"{carpeta}/chm.npz", lambda: copas(carpeta)); a_, (x0, y0, x1, y1) = c["a"], c["b"]
    if a_.ndim == 3: a_ = a_[0]
    sm = ndimage.gaussian_filter(a_.astype(np.float32), 1.3); mx = ndimage.maximum_filter(sm, 7); jj, ii = np.where((sm == mx) & (sm > 2.6)); hh = ndimage.maximum_filter(a_, 3)[jj, ii]
    mxx, myy = x0 + (ii + .5) / a_.shape[1] * (x1 - x0), y1 - (jj + .5) / a_.shape[0] * (y1 - y0)
    tx, tz = a_escena(mxx / 6378137 * 180 / math.pi, np.degrees(2 * np.arctan(np.exp(myy / 6378137)) - math.pi / 2))
    k = (np.hypot(tx, tz) < 5600) | (np.hypot(tx - ARCA[0], tz - ARCA[1]) < 1500); tx, tz, hh = tx[k], tz[k], hh[k]; print("máximos", len(tx))
    verde = ndimage.uniform_filter(FC.astype(np.float32), (5, 5, 0)); verde = (verde[..., 1] > verde[..., 0] + 9) & (verde[..., 1] > verde[..., 2] + 12) & (verde.sum(-1) < 270)      # las arboledas que se ven en la foto y el mapa de copas se deja
    ya = cKDTree(np.c_[tx, tz]); gg = np.arange(-RC + 20, RC - 20, 6.); gx, gz = [q.ravel() + np.random.default_rng(3).uniform(-1.9, 1.9, q.size) for q in np.meshgrid(gg, gg)]
    k = verde[((gz + RC) / (2 * RC) * len(FC)).astype(int), ((gx + RC) / (2 * RC) * len(FC)).astype(int)] & (ya.query(np.c_[gx, gz])[0] > 5.2); print("de la foto", int(k.sum())); nuevo = np.r_[np.zeros(len(tx), bool), np.ones(int(k.sum()), bool)]
    tx, tz, hh = np.r_[tx, gx[k]], np.r_[tz, gz[k]], np.r_[hh, np.random.default_rng(4).uniform(6, 11, int(k.sum()))]
    pts = shapely.points(tx, tz); mal = np.zeros(len(pts), bool)
    mal |= shapely.contains(zona, pts) | shapely.contains(rio, pts) | shapely.contains(LETRAS, pts)
    mal[np.unique(shapely.STRtree([g.buffer(1.2) for _, g in casas]).query(pts, predicate="within")[0])] = True
    AN = {9: 1, 0: 1, 1: 2.3, 2: 3.4, 3: 4.3, 4: 5, 5: 6, 6: 7, 7: 8, 8: 4}; mal[np.unique(shapely.STRtree([shapely.LineString(p).buffer(AN[v["k"]]) for v, p, _, _ in buenas if len(p) > 1]).query(pts, predicate="within")[0])] = True
    mal[np.unique(shapely.STRtree([q for _, g in G["water"] for p in polis(g) for q in polis(p.buffer(-.8))]).query(pts, predicate="within")[0])] = True      # ni en los lagos
    mal[np.unique(shapely.STRtree([p for k, p, _ in manchas if k == 2] + [shapely.Polygon(p.exterior) for _, g in G["building"] for p in polis(g) if any(shapely.Polygon(i).area > 2500 for i in p.interiors)]).query(pts, predicate="within")[0])] = True
    tx, tz, hh, nuevo = tx[~mal], tz[~mal], hh[~mal], nuevo[~mal]; enc = im[np.clip(((tz + R) / 10).astype(int), 0, 1439), np.clip(((tx + R) / 10).astype(int), 0, 1439)] > 80
    azar = np.random.default_rng(7).random(len(tx)); nota = np.hypot(tx, tz) / 4000 - enc * .9 - np.clip(hh, 0, 16) / 22 + azar * .6 - nuevo * .5 - (np.hypot(tx - ARCA[0], tz - ARCA[1]) < RA) * 1.2; k = np.argsort(nota)[:33000]
    OSM = [(g.x, g.y, 6.) for d, g in G["land"] if d.get("class") == "tree" and g.geom_type == "Point" and not g.within(zona) and not g.within(LETRAS)]
    tt = cKDTree(np.c_[tx[k], tz[k]]); extra = [o for o in OSM if tt.query(o[:2])[0] > 4.5]; ar = [(tx[i], tz[i], float(hh[i])) for i in k] + extra
    ar.sort(key=lambda p: (int((p[0] + 9000) // 400), int((p[1] + 9000) // 400), int(p[0] // 50), p[1])); f = bloque["arboles"] = Flujo(); f.u(len(ar)); a = (0, 0)
    for x, z, h in ar: b = (round(x * 2), round(z * 2)); f.s(b[0] - a[0]); f.s(b[1] - a[1]); f.u(min(25, round(h))); a = b
    print("árboles", len(ar), "de", len(tx), "y del mapa", len(extra), len(f.b))

    # ---------------------------------------------------------------- cosas sueltas y negocios
    COSA = {"power_tower": 1, "bus_stop": 2, "crossing": 3, "communication_tower": 4, "mobile_phone_tower": 4, "communication_pole": 4, "water_tower": 5, "fountain": 6, "street_lamp": 7, "bench": 8, "generator": 9, "silo": 10, "storage_tank": 10, "pedestrian_crossing": 3, "stop": 11, "give_way": 12, "traffic_signals": 13}
    cosas = []
    for d, g in G["infrastructure"]:
        k = COSA.get(d.get("class"), 0); c0 = g.centroid
        if k and not c0.within(nucleo): cosas.append((k, c0.x, c0.y, nombre(d)))
    f = bloque["cosas"] = Flujo(); f.u(len(cosas)); a = (0, 0)
    for k, x, z, n in sorted(cosas, key=lambda p: (p[0], p[1])): f.u(k); f.u(nom(n)); a = f.puntos([(x, z)], a)
    muros = []                                  # 1 muralla, 2 tapia, 3 seto, 4 verja, 5 muro de contención; los tres primeros, con grosor o con planta
    paso = shapely.STRtree([shapely.LineString(p).buffer(AN[v["k"]] + .4) for v, p, _, _ in buenas if v["k"] > 0]); hace = {"city_wall": 1, "wall": 2, "hedge": 3, "fence": 4, "retaining_wall": 5}
    for d, g in G["infrastructure"]:
        k = hace.get(d.get("class"), 0)
        if not k or nombre(d) in ("Puerta de Zamora", "Pavimentos Moro") or (nombre(d) or "").startswith("Alcazaba") or g.distance(centro) > 6600: continue
        g = g.difference(nucleo) if k > 1 else g
        if k == 3: g = g.difference(LETRAS)
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and (k == 1 or k == 3 and q.area > 4):
                q = q.simplify(.5 if k == 1 else .3)
                for h in polis(q if k == 1 else q.difference(shapely.unary_union([paso.geometries[j] for j in paso.query(q)]))): muros.append((k, 1, list(h.exterior.coords)[:-1], [list(i.coords)[:-1] for i in h.interiors]))
                continue
            q = q.exterior if q.geom_type == "Polygon" else q
            if q.geom_type not in ("LineString", "LinearRing"): continue
            q = shapely.LineString(q.coords).difference(shapely.unary_union([paso.geometries[j] for j in paso.query(q)])).simplify(.25)
            for l in getattr(q, "geoms", [q]):
                if l.geom_type == "LineString" and l.length > 1.2: muros.append((k, 0, list(l.coords), []))
    # el murete de piedra y su verja, en la orilla de la ciudad, a la altura de la Ronda del Cañillo (fotos de Google Maps); es a ojo hasta dónde llega
    orilla = shapely.unary_union([g for _, g in rios]).buffer(1.6).boundary.intersection(shapely.Polygon([(-20, -330), (345, -300), (345, -490), (-20, -490)]))
    orilla = shapely.line_merge(orilla) if orilla.geom_type == "MultiLineString" else orilla; l = max(getattr(orilla, "geoms", [orilla]), key=lambda g: g.length).simplify(.8); muros.append((6, 0, list(l.coords), [])); print("murete", round(l.length), [tuple(round(v) for v in p) for p in (l.coords[0], l.coords[-1])])
    f = bloque["muros"] = Flujo(); f.u(len(muros)); a = (0, 0)
    for k, cerrado, ps, hs in muros:
        f.u(k | cerrado * 8); f.u(1 + len(hs))
        for r in [ps] + hs: f.u(len(r)); a = f.puntos(r, a)
    print("muros", collections.Counter((k, c) for k, c, *_ in muros), len(f.b), "anchuras", sorted(anchas.items())[:60])
    lin = [g for d, g in G["infrastructure"] if d.get("class") in ("power_line", "minor_line") and g.geom_type == "LineString"]; f = bloque["cables"] = Flujo(); f.u(len(lin)); a = (0, 0)
    for g in lin: f.u(len(g.coords)); a = f.puntos(g.coords, a)
    print("cosas", collections.Counter(k for k, *_ in cosas), "cables", len(lin), collections.Counter(d.get("class") for d, _ in G["infrastructure"]).most_common(40))
    GRUPO = [("restaurant|pizz|burger|food_stand|diner|tapas|eat", 1), ("bar|pub|cafe|coffee|brewery|night|churr", 2), ("grocer|supermarket|food|butcher|fruit|fish|bak|deli|gourmet|wine|market|candy|ice_cream|dessert|liquor", 3), ("cloth|fashion|shoe|jewel|accessor|boutique|lingerie|bridal", 4), ("beauty|hair|spa|nail|barber|tattoo|cosmetic", 5), ("pharm|health|doctor|dent|clinic|optic|medical|physio|veter|hospital|eye", 6), ("bank|insur|lawyer|professional|real_estate|estate|account|notary|agency|financ", 7), ("school|educ|academy|college|universi", 8), ("auto|car_|tire|motor|gas_station|garage", 9), ("gym|sport|fitness|dance|swim", 10), ("hotel|hostel|lodging|accommodation", 12), ("store|shop|retail|florist|flower|book|hardware|furniture|electronic|phone|gift|tobacco|lottery|laundry|stationery|pet|toy|jewel", 11)]
    f = bloque["negocios"] = Flujo(); vis = {}; 
    for x, z, n, k in lugares: vis.setdefault((n.lower(), round(x / 25), round(z / 25)), (x, z, n, k))
    ng = sorted(vis.values(), key=lambda p: (int(p[0] // 200), p[1])); f.u(len(ng)); a = (0, 0)
    for x, z, n, k in ng: f.u(next((v for r, v in GRUPO if re.search(r, k)), 0)); f.u(nom(n)); b = (round(x * 2), round(z * 2)); f.s(b[0] - a[0]); f.s(b[1] - a[1]); a = b
    sitios = []
    for d, g in G["land_use"] + G["building"]:
        n = nombre(d)
        if n: sitios.append([n, d.get("class") or "", round(g.centroid.x), round(g.centroid.y), round(g.area)])

    # ---------------------------------------------------------------- escribir
    todo = bytearray(); trozos = {}
    for k, f in bloque.items(): trozos[k] = [len(todo), len(f.b)]; todo += f.b
    z = zlib.compress(bytes(todo), 9); cab = {"generado": ed, "trozos": trozos, "nombres": nombres}
    with open(JS, "w", encoding="utf-8") as o:
        o.write("// Lo escribe scripts/tienda_talavera.py. OpenStreetMap (ODbL) y Overture Maps, IGN (CC BY 4.0), Meta y WRI (CC BY 4.0), Copernicus Sentinel-2 y Terrain Tiles. No se toca a mano.\n"
                '(function (r, v) { if (typeof module === "object" && module.exports) module.exports = v; else r.TIENDA_TALAVERA = v; })(typeof self !== "undefined" ? self : this, {"datos":"' + base64.b64encode(z).decode() + '",' + json.dumps(cab, ensure_ascii=False, separators=(",", ":"))[1:] + ");\n")
    json.dump(sitios, open(f"{carpeta}/sitios.json", "w"), ensure_ascii=False)
    def saca(a, n, q): Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(IMG + n, quality=q, optimize=True, progressive=True)
    for n, a, q in (("talavera-centro", FC, 66), ("talavera-cerca", FX, 66)): saca(a if n == "talavera-centro" else np.asarray(Image.fromarray(a).resize((3072, 3072), Image.LANCZOS)), n + ".webp", q); saca(np.asarray(Image.fromarray(a).resize((2048, 2048), Image.LANCZOS)), n + "-m.webp", q)
    saca(FA, "talavera-arca.webp", 62); saca(np.asarray(Image.fromarray(FA).resize((1024, 1024), Image.LANCZOS)), "talavera-arca-m.webp", 62); saca(FL, "talavera-lejos.jpg", 82); saca(im, "talavera-urbano.jpg", 80)
    print({k: v[1] for k, v in trozos.items()}, "comprimido", len(z), "nombres", len(nombres), {n: os.path.getsize(IMG + n) for n in os.listdir(IMG)}, os.path.getsize(JS))


if __name__ == "__main__":
    main()
