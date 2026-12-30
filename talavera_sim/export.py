"""Export the simulated city to the compact dataset the web app reads."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

from . import catalog as cat_mod
from . import economics as eco
from .geo import haversine, simplify
from .model import City, kmeans_profiles, zone_key

WEEKEND_RATES = {p: r * eco.WEEKEND_RATES.get(p, 1.0) for p, r in eco.TRIP_RATES.items()}
SUNDAY_RATES = {
    "trabajo": 0.02, "colegio": 0.01, "compra_diaria": 0.18, "compra_ocio": 0.30,
    "hosteleria": 0.42, "servicios": 0.05, "salud": 0.03, "paseo": 0.42,
}

CLASSES = ["footway", "pedestrian", "living_street", "steps", "residential", "service",
           "unclassified", "cycleway", "tertiary", "tertiary_link", "secondary",
           "secondary_link", "primary", "primary_link"]

SECTORS = [(0.0, "Centro"), (45, "Noreste"), (90, "Este"), (135, "Sureste"),
           (180, "Sur"), (225, "Suroeste"), (270, "Oeste"), (315, "Noroeste")]


def sector_label(dx: float, dy: float, dist: float) -> str:
    if dist < 550:
        return "Centro"
    ang = (math.degrees(math.atan2(dy, dx)) + 360) % 360
    best = min(SECTORS[1:], key=lambda s: abs(((ang - s[0] + 180) % 360) - 180))
    ring = "interior" if dist < 1600 else "exterior"
    return f"{best[1]} {ring}"


def _flow_int(v: float) -> int:
    return int(round(v))


def build(city: City, weekend_city: City, sunday_city: City,
          places_path: str | None = None) -> dict:
    segs = city.segments
    names = sorted({s["name"] for s in segs if s["name"]})
    name_idx = {n: i for i, n in enumerate(names)}
    cls_idx = {c: i for i, c in enumerate(CLASSES)}

    hourly = city.hourly()
    profiles, assign = kmeans_profiles(hourly, k=8)
    profiles = [[round(v * 1000) / 1000 for v in p] for p in profiles]

    rows = []
    for i, seg in enumerate(segs):
        rows.append([
            round(seg["a"][0], 1), round(seg["a"][1], 1),
            round(seg["b"][0], 1), round(seg["b"][1], 1),
            name_idx.get(seg["name"], -1) if seg["name"] else -1,
            cls_idx.get(seg["highway"], -1),
            _flow_int(city.seg_daily.get(i, 0.0)),
            _flow_int(weekend_city.seg_daily.get(i, 0.0)),
            assign.get(i, -1),
        ])

    # businesses
    wk = {b.id: b for b in weekend_city.businesses}
    sd = {b.id: b for b in sunday_city.businesses}
    biz = []
    for b in city.businesses:
        biz.append({
            "id": b.id, "n": b.name, "c": b.category,
            "x": round(b.x, 1), "y": round(b.y, 1),
            "s": b.street or "",
            "v": _flow_int(b.visits),
            "vw": _flow_int(wk[b.id].visits) if b.id in wk else 0,
            "vs": _flow_int(sd[b.id].visits) if b.id in sd else 0,
            "r": _flow_int(b.revenue),
            "p": _flow_int(b.passing),
            "e": int(b.employees),
            "t": b.osm_value,
        })

    # zones
    zones = []
    for z in city.zones.values():
        if z.residents < 1 and z.jobs <= 0:
            continue
        zones.append({
            "x": round(z.x, 1), "y": round(z.y, 1),
            "res": _flow_int(z.residents), "jobs": _flow_int(z.jobs),
            "lb": sector_label(z.x, z.y, math.hypot(z.x, z.y)),
        })

    # street table
    streets = city.street_table()
    peak = {}
    for h in range(24):
        for i, v in enumerate(hourly[h]):
            if v > peak.get(i, -1):
                peak[i] = v
    street_peak = defaultdict(float)
    for i, seg in enumerate(segs):
        if seg["name"]:
            street_peak[seg["name"]] = max(street_peak[seg["name"]], peak.get(i, 0.0))
    for row in streets:
        row["peak_hour"] = round(street_peak.get(row["name"], 0.0))
        row["footfall"] = round(row["footfall"])
        row["length_m"] = round(row["length_m"])
        row["class"] = _street_class(row["name"], row["footfall"], city)

    # --- motor de viabilidad para la app: denominadores Huff por zona y propósito
    huff = _huff_engine(city)

    # tejido empresarial para el canal b2b
    universe = [b for b in city.businesses
                if b.employees >= 2 and b.category not in ("administracion", "educacion")]
    b2b = {
        "empresas": len(universe),
        "por_categoria": dict(Counter(b.category for b in universe).most_common()),
        "empleo_local": round(sum(b.employees for b in city.businesses)),
    }

    # category totals
    cat_totals = defaultdict(lambda: {"count": 0, "visits": 0, "revenue": 0.0, "jobs": 0.0})
    for b in city.businesses:
        c = cat_totals[b.category]
        c["count"] += 1
        c["visits"] += b.visits
        c["revenue"] += b.revenue
        c["jobs"] += b.employees

    # opportunity: demand vs supply per category in each sector
    opportunities = _opportunities(city)

    layers = {"bus": [], "parking": [], "heritage": []}
    for t in city.transit:
        x, y = city.proj.to_xy(t["lat"], t["lon"])
        layers["bus" if t["kind"] == "bus_stop" else "parking"].append(
            {"x": round(x, 1), "y": round(y, 1), "n": t["name"]})
    if places_path:
        layers["heritage"] = _heritage(city, places_path)
    layers["fondo"] = _background(city, "raw/osm_water.json")

    trips_day = sum(city.seg_flow[p][i] for p in city.seg_flow for i in city.seg_flow[p])
    return {
        "meta": {
            "ciudad": "Talavera de la Reina",
            "generado": "2026-12-30",
            "poblacion": round(city.population),
            "poblacion_municipio_ine2026": eco.POP_MUNICIPALITY_INE_2026,
            "viviendas_osm": len(city.buildings),
            "negocios": len(city.businesses),
            "calles": len([s for s in streets if s["name"] != "(sin nombre)"]),
            "segmentos": len(segs),
            "km_red": round(sum(s["length"] for s in segs) / 1000, 1),
            "viajes_peatones_dia": round(trips_day),
            "pases_dia": round(sum(city.seg_daily.values())),
            "esquinas": len(city.graph.nodes),
            "radio_m": city.radius,
            "fuente": "OpenStreetMap (Overpass, 30-dic-2026) + INE padrón 2026",
            "supuestos": eco.ASSUMPTIONS,
            "categorias": {k: eco.CATEGORY_LABEL.get(k, k) for k in
                           {b.category for b in city.businesses}},
        },
        "seg": rows,
        "names": names,
        "classes": CLASSES,
        "profiles": profiles,
        "streets": streets,
        "biz": biz,
        "zones": zones,
        "cat": {k: {kk: round(vv) if isinstance(vv, float) else vv for kk, vv in v.items()}
                for k, v in cat_totals.items()},
        "huff": huff,
        "b2b": b2b,
        "catalogo": cat_mod.CATALOG,
        "costes": cat_mod.COSTS,
        "margen": cat_mod.MARGEN,
        "econ": {k: {"ticket": v[1], "conv": v[2], "emp": v[0], "m2": v[3]}
                 for k, v in eco.ECONOMICS.items()},
        "alquiler": eco.RENT,
        "perfiles": {"laborable": eco.TRIP_RATES,
                     "sabado": {k: round(v, 4) for k, v in WEEKEND_RATES.items()},
                     "domingo": SUNDAY_RATES},
        "opp": opportunities,
        "layers": layers,
    }


def _huff_engine(city: City) -> dict:
    """Per-zone Huff denominators so the app can price a new business anywhere."""
    zones = [z for z in city.zones.values() if z.residents > 1]
    purposes = ["compra_diaria", "compra_ocio", "hosteleria", "servicios", "salud", "paseo"]
    denom: dict[str, list[float]] = {}
    for purpose in purposes:
        beta = eco.BETA[purpose]
        weights = eco.PURPOSE_CATEGORIES[purpose]
        dests = [(b, weights.get(b.category, 0.0) * max(b.employees, 1.0))
                 for b in city.businesses if weights.get(b.category, 0.0) > 0]
        col = []
        for z in zones:
            total = 0.0
            for b, w in dests:
                d = math.hypot(b.x - z.x, b.y - z.y) * eco.ASSUMPTIONS["detour_factor"]
                total += w * math.exp(-d / beta)
            col.append(round(total, 2))
        denom[purpose] = col
    return {
        "zonas": [[round(z.x, 1), round(z.y, 1), round(z.residents, 1)] for z in zones],
        "denom": denom,
        "beta": {p: eco.BETA[p] for p in purposes},
        "pesos": {p: eco.PURPOSE_CATEGORIES[p] for p in purposes},
        "tasas": eco.TRIP_RATES,
        "detour": eco.ASSUMPTIONS["detour_factor"],
    }


def _street_class(name: str, footfall: float, city: City) -> str:
    if footfall > 6000:
        return "centro"
    if footfall > 2500:
        return "eje"
    if footfall > 800:
        return "barrio"
    return "periferia"


def _opportunities(city: City) -> list[dict]:
    """Demand index vs supply per sector and category."""
    sectors: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    demand: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for purpose, cats in eco.PURPOSE_CATEGORIES.items():
        for (p, zk), trips in city.od_summary.items():
            if p != purpose:
                continue
            z = city.zones.get(zk)
            if z is None:
                continue
            label = sector_label(z.x, z.y, math.hypot(z.x, z.y))
            for cat, w in cats.items():
                demand[label][cat] += trips * w
    for b in city.businesses:
        label = sector_label(b.x, b.y, math.hypot(b.x, b.y))
        sectors[label][b.category] += 1
    out = []
    for label, cats in demand.items():
        for cat, dem in cats.items():
            supply = sectors[label].get(cat, 0)
            if dem < 200:
                continue
            out.append({"zona": label, "cat": cat, "demanda": round(dem),
                        "negocios": int(supply),
                        "ratio": round(dem / max(supply, 1))})
    out.sort(key=lambda r: -r["ratio"])
    return out[:200]


def _background(city: City, path: str) -> list[dict]:
    """Río, canales, agua y zonas verdes: solo para que el mapa se lea."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError:
        return []
    out = []
    for el in data["elements"]:
        tags = el.get("tags") or {}
        geom = el.get("geometry") or []
        if len(geom) < 2:
            continue
        pts = [city.proj.to_xy(p["lat"], p["lon"]) for p in geom]
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        if math.hypot(mx, my) > city.radius + 1200:
            continue
        kind = ("rio" if tags.get("waterway") in ("river", "canal", "stream")
                else "parque" if tags.get("leisure") in ("park", "garden")
                else "agua")
        simple = simplify(pts, 3.0)
        out.append({"k": kind,
                    "p": [[round(x, 0), round(y, 0)] for x, y in simple],
                    "c": kind != "rio"})
    return out


def _heritage(city: City, path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError:
        return []
    out = []
    for el in data["elements"]:
        tags = el.get("tags") or {}
        if not (tags.get("historic") or tags.get("tourism") in
                ("attraction", "museum", "viewpoint", "artwork")):
            continue
        if not tags.get("name"):
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None:
            continue
        if haversine(eco.CENTER[0], eco.CENTER[1], lat, lon) > city.radius:
            continue
        x, y = city.proj.to_xy(lat, lon)
        out.append({"x": round(x, 1), "y": round(y, 1), "n": tags["name"],
                    "k": tags.get("historic") or tags.get("tourism")})
    return out


def save(dataset: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dataset, fh, ensure_ascii=False, separators=(",", ":"))
