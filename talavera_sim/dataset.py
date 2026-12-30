"""Reconstruye la ciudad desde docs/data.json, sin descargar nada de OpenStreetMap.

El dataset que lee la app guarda todo lo que el modelo necesita: los tramos de calle, los
residentes y empleos por celda, los locales y los aparcamientos por donde entran los
visitantes. Con eso se puede volver a simular la ciudad entera en un clon recién bajado,
donde ``raw/*.json`` no está porque git lo ignora.
"""
from __future__ import annotations

import json
import math
import os

from . import economics as eco
from . import sectores
from .geo import Projection
from .model import City
from .network import Graph

RAW = "raw/osm_urban.json"
DATASET = "docs/data.json"


def ciudad_desde_dataset(path: str = DATASET) -> City:
    """Ciudad sin simular, igual que ``City(raw)`` salvo el redondeo a decímetros."""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    city = City.__new__(City)
    city.proj = Projection(*eco.CENTER)
    city.radius = d["meta"]["radio_m"]
    city.population = d["meta"]["poblacion"]
    city.raw_roads, city.buildings, city.pois, city.landuse = [], [], [], []
    city.n_edificios = d["meta"]["viviendas_osm"]
    city.capas = d["layers"]
    city.segments = [{
        "name": d["names"][s[4]] if s[4] >= 0 else None,
        "highway": d["classes"][s[5]] if s[5] >= 0 else "service",
        "a": (s[0], s[1]), "b": (s[2], s[3]),
        "length": math.dist((s[0], s[1]), (s[2], s[3])),
        "oneway": False,
    } for s in d["seg"]]
    city.graph = Graph.build(city.segments)
    city.zones, city.businesses, city.seg_flow = {}, [], {}
    city._build_zones()
    for x, y, _, edificios, *_ in d["zonas"]:
        city._zone(x, y).edificios = edificios
    city._reparte_vecinos()
    city.gasto_visita, city.dias_ano = d["gasto_visita"], d["dias_ano"]
    city.transit = []
    for t in d["layers"]["parking"]:
        lat, lon = city.proj.to_latlon(t["x"], t["y"])
        city.transit.append({"kind": "parking", "name": t["n"], "lat": lat, "lon": lon})
    for i, b in enumerate(d["biz"]):
        lat, lon = city.proj.to_latlon(b["x"], b["y"])
        city._zone(b["x"], b["y"]).businesses.append(i)
        city.businesses.append(eco.Business(
            id=b["id"], name=b["n"], category=b["c"], osm_kind="", osm_value=b["t"],
            lat=lat, lon=lon, x=b["x"], y=b["y"], employees=float(b["e"]),
            sector=sectores.sector_de(b["c"], b["t"])))
    city._assign_business_streets()
    for z in city.zones.values():
        z.jobs = sum(city.businesses[i].employees for i in z.businesses)
    city._attach_nodes()
    return city


def cargar(raw: str = RAW, dataset: str = DATASET) -> City:
    """La ciudad desde el extracto de OSM si está descargado; si no, desde el dataset."""
    if not os.path.exists(raw):
        return ciudad_desde_dataset(dataset)
    city = City(raw)
    if os.path.exists(dataset):
        with open(dataset, encoding="utf-8") as fh:
            d = json.load(fh)
        city.gasto_visita, city.dias_ano = d.get("gasto_visita", {}), d.get("dias_ano", {})
    return city
