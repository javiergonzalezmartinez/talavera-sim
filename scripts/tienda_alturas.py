"""Plantas de los edificios que el mapa no dice, a partir del modelo de superficie Copernicus GLO-30 (radar, 30 metros por píxel).

El modelo mide el suelo con lo que tiene encima. Restándole el suelo y repartiendo lo que sobra entre la parte del píxel que está edificada
sale una altura media. Se pasa a plantas con una escala sacada de los edificios de Talavera cuyas plantas sí se conocen: la mitad de los de
una planta dan menos de 2,3 metros; los de tres, 5,5; los de cinco, 6,9; los de siete, 10,5. Es una estimación: puede fallar en una o dos
plantas, y más en un edificio alto y suelto.
"""
from __future__ import annotations

import os
import pickle

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from shapely import wkb

HOJA = "Copernicus_DSM_COG_10_N39_00_W005_00_DEM"
CAJA = (-4.93, 39.89, -4.73, 39.9999)
ESCALA = ([0, 2.3, 5, 6.5, 8, 10.5, 15, 20], [1, 1.6, 2.8, 4, 5, 7, 9, 11])


def superficie(carpeta):
    ruta = f"{carpeta}/dsm.pkl"
    if not os.path.exists(ruta):
        os.environ.update(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR")
        import rasterio
        from rasterio.windows import from_bounds
        with rasterio.open(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{HOJA}/{HOJA}.tif") as r:
            a = r.read(1, window=from_bounds(*CAJA, r.transform))
        with open(ruta, "wb") as f:
            pickle.dump((a, CAJA), f)
    with open(ruta, "rb") as f:
        return pickle.load(f)


def estimador(casas, carpeta="/tmp/cat"):
    """De los edificios de Overture a una función (longitud, latitud) → plantas estimadas."""
    a, (w, s, e, n) = superficie(carpeta)
    H, W = a.shape
    K = 6
    im = Image.new("F", (W * K, H * K)); dr = ImageDraw.Draw(im)
    for d in casas:
        g = d["geometry"]; g = g if hasattr(g, "geom_type") else wkb.loads(g)
        for q in getattr(g, "geoms", [g]):
            dr.polygon([((p[0] - w) / (e - w) * W * K, (n - p[1]) / (n - s) * H * K) for p in q.exterior.coords], fill=1.)
    lleno = np.asarray(im).reshape(H, K, W, K).mean((1, 3))
    libre = lleno < .12
    suelo = nd.gaussian_filter(np.where(libre, a, 0), 4) / np.maximum(nd.gaussian_filter(libre.astype(float), 4), 1e-3)
    suelo = np.minimum(suelo, nd.gaussian_filter(nd.percentile_filter(a, 15, 9), 2) + 2)
    sobra, lleno = a - suelo, np.maximum(nd.gaussian_filter(lleno, .6), .3)

    def plantas(lo, la):
        p = [[(n - la) / (n - s) * H - .5], [(lo - w) / (e - w) * W - .5]]
        return float(np.interp(nd.map_coordinates(sobra, p, order=1, mode="nearest")[0] / nd.map_coordinates(lleno, p, order=1, mode="nearest")[0], *ESCALA))
    return plantas


def redondea(x, area, clase=None, nombre=None):
    """Con lo que se sabe del edificio: un cobertizo tiene una planta, un chalé no pasa de tres y un bloque no baja de tres."""
    if area < 45: return 1
    if clase in ("house", "detached", "semidetached_house", "terrace", "bungalow"): return max(1, min(3, round(x)))
    if clase == "apartments": x = max(3.6, x)
    if (nombre or "").startswith("Torre "): x = max(10, x)
    return max(1, round(x) if area > 90 else min(3, round(x)))
