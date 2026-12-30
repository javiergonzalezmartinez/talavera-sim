"""Export the simulated city to the compact dataset the web app reads."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

from . import catalog as cat_mod
from . import datos
from . import economics as eco
from . import sectores
from .geo import haversine, simplify
from .mercado import Mercado
from .model import City, kmeans_profiles



def _al_total(tasas: dict[str, float], dia: str) -> dict[str, float]:
    """El reparto entre motivos es un supuesto; cuánto baja el total frente a un laborable está medido."""
    k = datos.MOVILIDAD["finde"][dia] * sum(eco.TRIP_RATES.values()) / sum(tasas.values())
    return {p: round(r * k, 4) for p, r in tasas.items()}


WEEKEND_RATES = _al_total({p: r * eco.WEEKEND_RATES.get(p, 1.0) for p, r in eco.TRIP_RATES.items()}, "sabado")
SUNDAY_RATES = _al_total({
    "trabajo": 0.02, "colegio": 0.01, "compra_diaria": 0.18, "compra_ocio": 0.30,
    "hosteleria": 0.42, "servicios": 0.05, "salud": 0.03, "paseo": 0.42}, "domingo")
#: Gente de fuera que anda por la calle cada tipo de día, por vecino.
FUERA = {dia: n / eco.POP_CITY_2025 for dia, n in datos.VISITANTES.items()}

CLASSES = ["footway", "pedestrian", "living_street", "steps", "residential", "service",
           "unclassified", "cycleway", "tertiary", "tertiary_link", "secondary",
           "secondary_link", "primary", "primary_link"]

SECTORS = [(0.0, "Centro"), (45, "Noreste"), (90, "Este"), (135, "Sureste"),
           (180, "Sur"), (225, "Suroeste"), (270, "Oeste"), (315, "Noroeste")]


NOMBRE_SECTOR = {
    "bar": "Bares y cafeterías", "restaurante": "Restaurantes", "supermercado": "Supermercados y tiendas de comida",
    "fruteria": "Fruterías", "carniceria": "Carnicerías", "panaderia": "Panaderías y pastelerías", "ropa": "Tiendas de ropa",
    "calzado": "Zapaterías", "joyeria": "Joyerías", "cosmetica": "Perfumerías", "farmacia": "Farmacias",
    "textil_hogar": "Mercerías y textil", "ferreteria": "Ferreterías", "muebles": "Muebles y hogar",
    "electrodomesticos": "Electrodomésticos", "telefonia": "Telefonía", "papeleria": "Papelerías", "libreria": "Librerías",
    "taller": "Talleres", "peluqueria": "Peluquerías y estética", "dentista": "Dentistas", "medico": "Clínicas",
    "veterinario": "Veterinarios", "gimnasio": "Gimnasios", "academia": "Academias", "inmobiliaria": "Inmobiliarias",
    "viajes": "Agencias de viajes", "motos": "Motos", "reparacion": "Arreglos y reparaciones", "deportes": "Deportes",
    "alimentacion": "Otras tiendas de comida", "consultoria": "Asesorías y consultorías", "bazar": "Bazares",
    "tintoreria": "Tintorerías", "informatica": "Informática", "sanitario": "Fisioterapia y otros sanitarios",
}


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
            _flow_int(sunday_city.seg_daily.get(i, 0.0)),
        ])

    # businesses
    mercado = Mercado(city)
    ventas = mercado.ventas_actuales(city)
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
            "a": _flow_int(ventas.get(b.id, 0.0)),
            "p": _flow_int(b.passing),
            "e": round(b.employees, 1), "k": b.sector,
            "t": b.osm_value,
        })

    # zones
    zones = []
    for z in city.zones.values():
        if z.residents < 1 and z.jobs <= 0:
            continue
        renta = {"renta": round(z.renta), "may": round(z.mayores, 1)} if z.residents >= 1 else {}
        zones.append({
            "x": round(z.x, 1), "y": round(z.y, 1),
            "res": _flow_int(z.residents), "jobs": _flow_int(z.jobs),
            "lb": sector_label(z.x, z.y, math.hypot(z.x, z.y)), **renta,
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

    capas = getattr(city, "capas", None)
    if capas:
        layers = capas   # ciudad reconstruida desde el dataset: las capas ya están hechas
    else:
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
            "viviendas_osm": getattr(city, "n_edificios", len(city.buildings)),
            "negocios": len(city.businesses),
            "calles": len([s for s in streets if s["name"] != "(sin nombre)"]),
            "segmentos": len(segs),
            "km_red": round(sum(s["length"] for s in segs) / 1000, 1),
            "viajes_peatones_dia": round(trips_day),
            "pases_dia": round(sum(city.seg_daily.values())),
            "esquinas": len(city.graph.nodes),
            "radio_m": city.radius,
            "centro": eco.CENTER,
            "fuente": f"OpenStreetMap (Overpass, 30-dic-2026), Overture Maps ({datos.LOCALES['edicion'][:10]}) e INE",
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
        "zonas": [[round(z.x, 1), round(z.y, 1), round(z.residents, 1), round(z.edificios, 2)]
                  for z in city.zones.values() if z.residents > 0 or z.edificios > 0],
        "censo": city.control_censo,
        "mercado": mercado.exporta(),
        "reparto": {"beta": {p: eco.BETA[p] for p in eco.PURPOSE_CATEGORIES},
                    "pesos": eco.PURPOSE_CATEGORIES, "tasas": eco.TRIP_RATES, "ida": round(datos.IDA, 3),
                    "horas": eco.HOURLY},
        "horarios": cat_mod.HORARIOS,
        "partido": cat_mod.PARTIDO,
        "domingo": cat_mod.DOMINGO,
        "gasto_visita": city.gasto_visita,
        "dias_ano": city.dias_ano,
        "b2b": b2b,
        "catalogo": cat_mod.CATALOG,
        "costes": cat_mod.COSTS,
        "margen": cat_mod.MARGEN,
        "econ": {k: {"emp": v[0], "m2": v[1]} for k, v in eco.ECONOMICS.items()},
        "sectores": {k: {"ventas": round(sectores.VENTAS[k]), "tocan": round(sectores.LOCALES[k]),
                         "ocupados": v["ocupados"], "actividad": v["actividad"]} for k, v in datos.INE["ventas_local"].items()},
        "fuentes": datos.fuentes(),
        "supuestos": datos.SUPUESTOS,
        "ayudas": datos.AYUDAS,
        "aforos": datos.aforos(),
        "empresas_nuevas": datos.EMPRESAS,
        "ciudad_ine": {
            "renta": datos.RENTA, "smi_mes": round(datos.SMI_MES), "sueldo_clm": datos.INE["salarios"]["clm_media"],
            "comarca": datos.COMARCA, "turistas_dia": round(datos.TURISTAS_DIA),
            "visitantes_dia": round(datos.VISITANTES_DIA), "movilidad": datos.MOVILIDAD, "turismo": datos.TURISMO,
            "supervivencia": datos.INE["supervivencia"]["total"], "gasto_clm": datos.INE["gasto"]["grupos_clm"]},
        "perfiles": {"laborable": eco.TRIP_RATES,
                     "sabado": {k: round(v, 4) for k, v in WEEKEND_RATES.items()},
                     "domingo": SUNDAY_RATES},
        "opp": opportunities,
        "layers": layers,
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
    """Locales de cada actividad que faltan en cada zona para que toquen a sus vecinos.

    Se reparten los que hay en el mapa: compararlos con los del INE diría sobre todo qué
    calles tiene OpenStreetMap sin dibujar.
    """
    vecinos: dict[str, float] = defaultdict(float)
    for z in city.zones.values():
        vecinos[sector_label(z.x, z.y, math.hypot(z.x, z.y))] += z.residents
    hay: dict[str, Counter] = defaultdict(Counter)
    for b in city.businesses:
        if b.sector:
            hay[b.sector][sector_label(b.x, b.y, math.hypot(b.x, b.y))] += 1
    tipos = {k: t["id"] for t in reversed(cat_mod.CATALOG) for k, w in t.get("compite", {}).items()
             if w == 1.0 and t["id"] != "custom"}
    total = sum(vecinos.values())
    out = []
    for sector, donde in hay.items():
        n = sum(donde.values())
        if n < 8 or sector == "otro_comercio":
            continue
        for zona, pob in vecinos.items():
            tocan = n * pob / total
            if tocan - donde[zona] >= 1:
                out.append({"zona": zona, "actividad": NOMBRE_SECTOR.get(sector, sector.capitalize()), "sector": sector,
                            "tipo": tipos.get(sector), "vecinos_pct": round(pob / total * 100, 1), "ciudad": n,
                            "tocan": round(tocan, 1), "hay": donde[zona], "faltan": round(tocan - donde[zona], 1)})
    out.sort(key=lambda r: -r["faltan"])
    return out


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
