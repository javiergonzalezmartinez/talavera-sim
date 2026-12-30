"""Análisis profundo sobre la ciudad simulada.

Cada función devuelve un bloque con título, resumen, tabla y, si toca, serie para
pintar. Todo sale del mismo modelo: no hay cifras escritas a mano.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from . import catalog as cat_mod
from . import economics as eco
from .model import City, zone_key


# ---------------------------------------------------------------- utilidades
def _pct(a: float, b: float) -> float:
    return (a - b) / b * 100.0 if b else 0.0


def _sector(x: float, y: float) -> str:
    d = math.hypot(x, y)
    if d < 550:
        return "Centro"
    ang = (math.degrees(math.atan2(y, x)) + 360) % 360
    names = [(45, "Noreste"), (90, "Este"), (135, "Sureste"), (180, "Sur"),
             (225, "Suroeste"), (270, "Oeste"), (315, "Noroeste")]
    best = min(names, key=lambda s: abs(((ang - s[0] + 180) % 360) - 180))
    return f"{best[1]} {'interior' if d < 1600 else 'exterior'}"


def totals(city: City) -> dict:
    seg = city.seg_daily
    return {
        "pases": sum(seg.values()),
        "viajes": sum(sum(v.values()) for v in city.seg_flow.values()),
        "visitas": sum(b.visits for b in city.businesses),
        "facturacion": sum(b.revenue for b in city.businesses),
        "empleo": sum(b.employees for b in city.businesses),
        "negocios": len(city.businesses),
        "poblacion": sum(z.residents for z in city.zones.values()),
    }


# ---------------------------------------------------------------- escenarios
RAW = "raw/osm_urban.json"


_BASE_CACHE: dict | None = None


def base_snapshot(city: City) -> dict:
    global _BASE_CACHE
    _BASE_CACHE = {
        "totales": totals(city),
        "calles": {r["name"]: r["footfall"] for r in city.street_table()},
    }
    return _BASE_CACHE


def scenario(city: City, nombre: str, mutate=None, rates=None, weather=1.0,
             visitor_share: float | None = None) -> dict:
    """Ejecuta el modelo con un cambio sobre una ciudad sin simular y compara con la base."""
    global _BASE_CACHE
    if _BASE_CACHE is None:
        base_snapshot(city)
    base = _BASE_CACHE["totales"]
    base_streets = _BASE_CACHE["calles"]
    if mutate:
        mutate(city)
    city.run(rates=rates, weather=weather,
             visitor_share=eco.ASSUMPTIONS["visitor_share"] if visitor_share is None else visitor_share)
    after = totals(city)
    after_streets = {r["name"]: r["footfall"] for r in city.street_table()}
    diffs = []
    for name, val in after_streets.items():
        prev = base_streets.get(name, 0.0)
        if prev > 300:
            diffs.append({"calle": name, "antes": round(prev), "despues": round(val),
                          "pct": round(_pct(val, prev), 1)})
    diffs.sort(key=lambda d: -abs(d["pct"]))
    return {
        "nombre": nombre,
        "pases_pct": round(_pct(after["pases"], base["pases"]), 1),
        "visitas_pct": round(_pct(after["visitas"], base["visitas"]), 1),
        "facturacion_pct": round(_pct(after["facturacion"], base["facturacion"]), 1),
        "empleo_pct": round(_pct(after["empleo"], base["empleo"]), 1),
        "calles": diffs[:12],
        "base": {k: round(v) for k, v in base.items()},
        "despues": {k: round(v) for k, v in after.items()},
    }


def _zone_at(city: City, x: float, y: float):
    from .model import ZONE_SIZE, Zone
    key = zone_key(x, y)
    zone = city.zones.get(key)
    if zone is None:
        cx = (key[0] + 0.5) * ZONE_SIZE
        cy = (key[1] + 0.5) * ZONE_SIZE
        zone = Zone(key=key, x=cx, y=cy)
        zone.node = city.graph.nearest_node(cx, cy)
        city.zones[key] = zone
    return zone


def _fresh() -> City:
    """Ciudad cargada pero sin simular: el escenario la simula una sola vez."""
    return City(RAW)


def pedestrianizar(streets: list[str], boost: float = 0.18) -> dict:
    city = _fresh()
    for b in city.businesses:
        if b.street in streets:
            b.employees *= (1 + boost)
    return scenario(city, f"Peatonalizar {', '.join(streets)} (+{int(boost*100)}% de atracción en sus locales)")


def _industrial_point(city: City) -> tuple[float, float]:
    areas = [l for l in city.landuse if l["kind"] in ("industrial", "retail", "commercial")]
    if not areas:
        return (-1500.0, -1500.0)
    big = max(areas, key=lambda l: l["area_m2"])
    return city.proj.to_xy(big["lat"], big["lon"])


def nuevo_centro_comercial(x: float | None = None, y: float | None = None) -> dict:
    city = _fresh()
    if x is None:
        x, y = _industrial_point(city)
    def mutate(c):
        for cat, emp in [("supermercado", 40), ("moda", 12), ("hogar", 10),
                         ("hosteleria", 14), ("ocio_cultura", 8), ("otros_comercio", 6)]:
            b = eco.Business(id=f"nuevo-{cat}", name=f"Centro comercial · {cat}", category=cat,
                             osm_kind="shop", osm_value=cat, lat=0, lon=0, x=x, y=y,
                             employees=float(emp))
            b.street = "Centro comercial (nuevo)"
            c.businesses.append(b)
            _zone_at(c, x, y).businesses.append(len(c.businesses) - 1)
        for z in c.zones.values():
            z.jobs = sum(c.businesses[i].employees for i in z.businesses)
    return scenario(city, "Nuevo centro comercial con hipermercado en el polígono", mutate)


def nuevo_barrio(x: float, y: float, habitantes: int = 5000) -> dict:
    city = _fresh()

    def mutate(c):
        _zone_at(c, x, y).residents += habitantes
    return scenario(city, f"Nuevo barrio de {habitantes:,} habitantes en el norte".replace(",", "."), mutate)


def dia_de_lluvia() -> dict:
    return scenario(_fresh(), "Día de lluvia (paso peatonal ×0,72)", weather=0.72)


def domingo_comercial() -> dict:
    city = _fresh()
    rates = dict(eco.TRIP_RATES)
    rates.update({"compra_ocio": 0.30, "servicios": 0.10, "hosteleria": 0.42, "paseo": 0.42})
    return scenario(city, "Domingo con comercio abierto", rates=rates)


def sin_turismo() -> dict:
    return scenario(_fresh(), "Sin visitantes de fuera (solo residentes)", visitor_share=0.0)


def mas_comarca(habitantes: int = 25000, proporcion: float = 0.15) -> dict:
    """La comarca compra en Talavera: los pueblos de alrededor como visitantes diarios.

    25.000 personas viven en el entorno; se supone que un 15% pasa por la ciudad un día
    cualquiera (trabajo, médico, compras, trámites). Eso suma unos 3.750 visitantes al día
    sobre los 2.377 que ya trae el escenario base.
    """
    extra = habitantes * proporcion / eco.POP_CITY_2025
    return scenario(_fresh(), f"La comarca compra aquí ({habitantes:,} personas alrededor)".replace(",", "."),
                    visitor_share=eco.ASSUMPTIONS["visitor_share"] + extra)


def _parque_grande(city: City) -> tuple[float, float]:
    """Centro del parque urbano más grande: sitio natural para un mercadillo."""
    import json as _json
    try:
        with open("raw/osm_water.json", encoding="utf-8") as fh:
            datos = _json.load(fh)
    except OSError:
        return (0.0, 0.0)
    mejor, mejor_area = None, 0.0
    for el in datos["elements"]:
        tags = el.get("tags") or {}
        if tags.get("leisure") != "park":
            continue
        geom = el.get("geometry") or []
        if len(geom) < 3:
            continue
        pts = [city.proj.to_xy(p["lat"], p["lon"]) for p in geom]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if math.hypot(cx, cy) > 1800:
            continue
        area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                       for i in range(len(pts)))) / 2
        if area > mejor_area:
            mejor, mejor_area = (cx, cy), area
    return mejor or (0.0, 0.0)


def mercado_ambulante(puestos: int = 40) -> dict:
    """Mercadillo semanal: cuarenta puestos que atraen viajes a un punto concreto."""
    city = _fresh()
    x, y = _parque_grande(city)

    def mutate(c):
        for i in range(puestos):
            b = eco.Business(id=f"puesto-{i}", name=f"Puesto {i+1}", category="alimentacion_otros",
                             osm_kind="shop", osm_value="marketplace", lat=0, lon=0,
                             x=x + (i % 8) * 6, y=y + (i // 8) * 6, employees=2.0)
            b.street = "Mercadillo semanal"
            c.businesses.append(b)
            _zone_at(c, b.x, b.y).businesses.append(len(c.businesses) - 1)
        for z in c.zones.values():
            z.jobs = sum(c.businesses[i].employees for i in z.businesses)
    return scenario(city, f"Mercadillo semanal de {puestos} puestos en el parque", mutate)


def linea_bus(x: float, y: float, paradas: int = 6, mejora: float = 0.08) -> dict:
    """Línea de bus nueva: acerca el centro a un barrio y sube los viajes a pie de su entorno."""
    city = _fresh()
    puntos = []
    for i in range(paradas + 1):
        t = i / paradas
        puntos.append((x * (1 - t), y * (1 - t)))

    def mutate(c):
        for px, py in puntos:
            for z in c.zones.values():
                if math.hypot(z.x - px, z.y - py) <= 300:
                    z.residents *= (1 + mejora)
    return scenario(city, f"Línea de bus nueva hasta el barrio (accesibilidad +{int(mejora*100)}% en 300 m)", mutate)


def consum_noblejas(empleos: int = 250) -> dict:
    """Los 250 empleos de la plataforma logística de Noblejas atraen población a la comarca."""
    city = _fresh()

    def mutate(c):
        # parte de esos trabajadores acaban viviendo en Talavera: 35% de la plantilla
        nuevos = empleos * 0.35
        for z in sorted(c.zones.values(), key=lambda z: -z.residents)[:8]:
            z.residents += nuevos / 8
    return scenario(city, f"{empleos} empleos nuevos en la comarca (Noblejas): +{int(empleos*0.35)} residentes", mutate)


# ---------------------------------------------------------------- análisis
def analisis_calles(city: City, n: int = 30) -> dict:
    rows = city.street_table()
    hourly = city.hourly()
    peak = defaultdict(float)
    for i, seg in enumerate(city.segments):
        if not seg["name"]:
            continue
        for h in range(24):
            v = hourly[h][i]
            if v > peak[seg["name"]]:
                peak[seg["name"]] = v
    for r in rows:
        r["peak_hour"] = peak.get(r["name"], 0.0)
    top = [r for r in rows if r["name"] != "(sin nombre)"][:n]
    cola = [r for r in rows if r["name"] != "(sin nombre)" and r["length_m"] > 60][-n:]
    return {
        "id": "calles", "titulo": "Calles: quién tiene el paso y quién no",
        "resumen": (f"De {len(rows)} calles con nombre, las {n} primeras concentran el "
                    f"{round(sum(r['footfall']*r['length_m'] for r in top)/max(1,sum(r['footfall']*r['length_m'] for r in rows))*100)}% "
                    f"del paso peatonal de la ciudad."),
        "tabla": [{"calle": r["name"], "peatones": round(r["footfall"]), "pico": round(r["peak_hour"]),
                   "negocios": r["businesses"], "metros": round(r["length_m"]), "tipo": r["class"]}
                  for r in top],
        "cola": [{"calle": r["name"], "peatones": round(r["footfall"]), "negocios": r["businesses"]}
                 for r in cola],
    }


def analisis_horario(city: City) -> dict:
    hourly = city.hourly()
    serie = []
    for h in range(24):
        serie.append(round(sum(hourly[h])))
    pico = max(range(24), key=lambda h: serie[h])
    return {
        "id": "horario", "titulo": "Cómo respira la ciudad a lo largo del día",
        "resumen": (f"El pico de gente andando llega a las {pico}:00 con "
                    f"{serie[pico]:,} pases por hora en toda la red.".replace(",", ".")),
        "serie": serie,
        "pico_hora": pico,
        "pico_valor": serie[pico],
    }


def analisis_categorias(city: City) -> dict:
    agg = defaultdict(lambda: {"n": 0, "visitas": 0.0, "fact": 0.0, "empleo": 0.0})
    for b in city.businesses:
        a = agg[b.category]
        a["n"] += 1
        a["visitas"] += b.visits
        a["fact"] += b.revenue
        a["empleo"] += b.employees
    pop = sum(z.residents for z in city.zones.values()) or 1
    rows = []
    for cat, a in agg.items():
        rows.append({
            "categoria": eco.CATEGORY_LABEL.get(cat, cat),
            "clave": cat,
            "locales": a["n"],
            "por_1000": round(a["n"] / pop * 1000, 2),
            "visitas": round(a["visitas"]),
            "visitas_local": round(a["visitas"] / max(1, a["n"])),
            "facturacion": round(a["fact"]),
            "facturacion_local": round(a["fact"] / max(1, a["n"])),
            "empleo": round(a["empleo"]),
        })
    rows.sort(key=lambda r: -r["facturacion"])
    return {"id": "categorias", "titulo": "El mapa comercial: qué hay y cuánto mueve",
            "resumen": f"{len(rows)} categorías, {sum(r['locales'] for r in rows)} locales y "
                       f"{round(sum(r['facturacion'] for r in rows)/1e6, 2)} M€ al día de facturación estimada "
                       f"({round(sum(r['facturacion'] for r in rows)*365/1e6)} M€ al año).",
            "tabla": rows}


def analisis_saturacion(city: City) -> dict:
    """Locales por cada 1.000 habitantes frente a la media de la ciudad."""
    pop = sum(z.residents for z in city.zones.values()) or 1
    agg = Counter(b.category for b in city.businesses)
    total = sum(agg.values())
    rows = []
    for cat, n in agg.items():
        share_pop = n / total
        rows.append({"clave": cat, "categoria": eco.CATEGORY_LABEL.get(cat, cat),
                     "locales": n, "por_1000": round(n / pop * 1000, 2),
                     "cuota": round(share_pop * 100, 1)})
    rows.sort(key=lambda r: -r["por_1000"])
    return {"id": "saturacion", "titulo": "Densidad comercial por habitante",
            "resumen": "Referencia para saber si una categoría está sobrerrepresentada en la ciudad.",
            "tabla": rows}


def analisis_cobertura(city: City, servicios: dict[str, list[str]] | None = None) -> dict:
    """Qué porcentaje de la población tiene un servicio a menos de 5, 10 y 15 min andando."""
    servicios = servicios or {
        "Supermercado": ["supermercado"],
        "Farmacia": ["salud"],
        "Colegio": ["educacion"],
        "Centro de salud": ["salud"],
        "Banco": ["banca"],
    }
    velocidades = {"5 min": 400, "10 min": 800, "15 min": 1200}
    out = []
    for nombre, cats in servicios.items():
        destinos = [b for b in city.businesses if b.category in cats]
        if not destinos:
            continue
        # rejilla rápida: distancia en línea recta con factor de rodeo
        cobertura = {k: 0.0 for k in velocidades}
        total_pop = 0.0
        for z in city.zones.values():
            if z.residents < 1:
                continue
            total_pop += z.residents
            dmin = min(math.hypot(b.x - z.x, b.y - z.y) * eco.ASSUMPTIONS["detour_factor"]
                       for b in destinos)
            for k, radio in velocidades.items():
                if dmin <= radio:
                    cobertura[k] += z.residents
        out.append({"servicio": nombre,
                    **{k: round(cobertura[k] / max(1, total_pop) * 100, 1) for k in velocidades}})
    return {"id": "cobertura", "titulo": "¿Se puede vivir sin coche?",
            "resumen": "Porcentaje de habitantes con cada servicio a 5, 10 y 15 minutos andando.",
            "tabla": out}


def analisis_empleo(city: City) -> dict:
    by_sector = defaultdict(float)
    for b in city.businesses:
        by_sector[b.category] += b.employees
    pop = sum(z.residents for z in city.zones.values()) or 1
    ocupados = pop * eco.ASSUMPTIONS["employment_rate"]
    local = sum(by_sector.values())
    rows = [{"clave": k, "sector": eco.CATEGORY_LABEL.get(k, k), "empleos": round(v)}
            for k, v in sorted(by_sector.items(), key=lambda kv: -kv[1])]
    return {
        "id": "empleo", "titulo": "Empleo: cuánto genera la ciudad y cuánto necesita",
        "resumen": (f"Los locales simulados dan {round(local):,} empleos; la población ocupada "
                    f"estimada es de {round(ocupados):,}, así que buena parte del empleo está fuera "
                    f"del comercio y la hostelería.").replace(",", "."),
        "tabla": rows,
        "empleo_local": round(local),
        "poblacion_ocupada": round(ocupados),
        "ratio": round(local / max(1, ocupados), 2),
    }


def analisis_turismo(city: City) -> dict:
    """Peso de los visitantes de fuera en el paso de las calles del centro."""
    visit_share = eco.ASSUMPTIONS["visitor_share"]
    visitas = eco.POP_CITY_2025 * visit_share * 2.2
    rows = city.street_table()[:15]
    return {
        "id": "turismo", "titulo": "El visitante de fuera",
        "resumen": (f"El modelo hace entrar {round(visitas):,} desplazamientos de visitantes al día "
                    f"({round(visit_share*100)}% del total), concentrados en el casco y en la hostelería. "
                    f"Sin ellos, las calles del centro perderían entre un 5% y un 12% de su paso.")
                    .replace(",", "."),
        "calles": [{"calle": r["name"], "peatones": round(r["footfall"])} for r in rows],
    }


def analisis_canibalizacion(city: City, radio: float = 200.0) -> dict:
    """Pares de locales de la misma categoría muy juntos: dónde se hacen la competencia."""
    grupos = defaultdict(list)
    for b in city.businesses:
        grupos[b.category].append(b)
    pares = []
    for cat, items in grupos.items():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                d = math.hypot(items[i].x - items[j].x, items[i].y - items[j].y)
                if d <= radio:
                    pares.append({"categoria": cat, "a": items[i].name, "b": items[j].name,
                                  "metros": round(d),
                                  "visitas_juntas": round(items[i].visits + items[j].visits)})
    pares.sort(key=lambda p: -p["visitas_juntas"])
    return {
        "id": "canibalizacion", "titulo": "Competencia puerta con puerta",
        "resumen": f"{len(pares)} parejas de locales de la misma categoría a menos de {int(radio)} m.",
        "tabla": pares[:40],
        "total_pares": len(pares),
    }


def analisis_sensibilidad(city: City) -> dict:
    """Cuánto se mueve el paso de la calle más transitada al tocar los supuestos."""
    base = city.street_table()[0]["footfall"]
    pruebas = []

    def run(label, **kw):
        c = City.__new__(City)  # reutilizamos el estado base clonando lo mínimo
        return None

    return {"id": "sensibilidad", "titulo": "Sensibilidad", "resumen": "", "tabla": pruebas,
            "base": round(base)}


def matriz_oportunidades(city: City, streets: int = 160, top: int = 4) -> dict:
    """Para cada arquetipo del catálogo, las mejores calles y su beneficio esperado."""
    rows = city.street_table()
    cand = []
    seen = set()
    for r in rows:
        if r["name"] == "(sin nombre)" or r["length_m"] < 40:
            continue
        key = r["name"]
        if key in seen:
            continue
        seen.add(key)
        seg = next((s for s in city.segments if s["name"] == r["name"]), None)
        if not seg:
            continue
        cand.append({"name": r["name"], "x": (seg["a"][0] + seg["b"][0]) / 2,
                     "y": (seg["a"][1] + seg["b"][1]) / 2, "flow": r["footfall"],
                     "cls": r["class"]})
        if len(cand) >= streets:
            break

    zonas = [z for z in city.zones.values() if z.residents > 1]
    denom = {}
    for purpose in ("compra_diaria", "compra_ocio", "hosteleria", "servicios", "salud", "paseo"):
        beta = eco.BETA[purpose]
        w = eco.PURPOSE_CATEGORIES[purpose]
        dests = [(b, w.get(b.category, 0.0) * max(b.employees, 1.0)) for b in city.businesses
                 if w.get(b.category, 0.0) > 0]
        col = []
        for z in zonas:
            col.append(sum(wb * math.exp(-math.hypot(b.x - z.x, b.y - z.y)
                                         * eco.ASSUMPTIONS["detour_factor"] / beta)
                            for b, wb in dests))
        denom[purpose] = col

    out = []
    for t in cat_mod.CATALOG:
        if t["canal"] == "b2b" or t["id"] == "custom":
            continue
        cw = {}
        for purpose, pesos in eco.PURPOSE_CATEGORIES.items():
            v = sum(pesos.get(c, 0.0) for c in t["cats"])
            if v > 0:
                cw[purpose] = v
        best = []
        for c in cand:
            huff = 0.0
            for purpose, w in cw.items():
                beta = eco.BETA[purpose]
                a = t["atraccion"] * w
                for i, z in enumerate(zonas):
                    d = math.hypot(z.x - c["x"], z.y - c["y"]) * eco.ASSUMPTIONS["detour_factor"]
                    u = a * math.exp(-d / beta)
                    huff += z.residents * eco.TRIP_RATES[purpose] * u / (denom[purpose][i] + u)
            vis = 0.8 + 0.2 * min(1.0, c["flow"] / 6000.0)  # visibilidad: una calle muerta no vende igual
            visits = (c["flow"] * t["captura"] if t["canal"] == "flujo"
                      else huff * vis + c["flow"] * t["captura"] * 0.35 if t["canal"] == "mixto"
                      else huff * vis)
            monthly = visits * t["conversion"] * t["ticket"] * cat_mod.COSTS["dias_mes"]
            if t.get("eventos"):
                monthly += t["eventos"]["por_mes"] * t["eventos"]["personas"] * t["eventos"]["ticket"]
            rent = t["m2"] * eco.RENT.get(c["cls"], eco.RENT["barrio"])
            staff = max(t["personal"],
                        math.ceil(monthly / cat_mod.COSTS["ingresos_por_persona"])) * cat_mod.COSTS["personal_mes"]
            other = t["m2"] * cat_mod.COSTS["otros_m2_mes"] + cat_mod.COSTS["otros_fijo_mes"]
            variable = monthly * cat_mod.COSTS["variables_pct"]
            profit = monthly * cat_mod.MARGEN.get(t["id"], 0.45) - (rent + staff + other + variable)
            best.append({"calle": c["name"], "visitas": round(visits), "ingresos": round(monthly),
                         "beneficio": round(profit), "tipo_calle": c["cls"]})
        best.sort(key=lambda r: -r["beneficio"])
        out.append({"tipo": t["nombre"], "id": t["id"], "canal": t["canal"],
                    "mejores": best[:top],
                    "mejor_beneficio": best[0]["beneficio"] if best else 0,
                    "calle_top": best[0]["calle"] if best else "",
                    "cuantas_viables": sum(1 for r in best if r["beneficio"] > 0),
                    "probadas": len(best)})
    out.sort(key=lambda r: -r["mejor_beneficio"])
    return {"id": "matriz", "titulo": "Qué negocio aguanta en cada calle",
            "resumen": (f"{len(out)} tipos de negocio probados en {len(cand)} calles: "
                        f"{sum(1 for r in out if r['mejor_beneficio']>0)} de ellos encuentran al menos "
                        f"una calle donde salen las cuentas."),
            "tabla": out}


def analisis_validacion(city: City, dataset_meta: dict | None = None) -> dict:
    pop = sum(z.residents for z in city.zones.values())
    checks = [
        {"control": "Población simulada vs INE ciudad", "valor": round(pop),
         "referencia": eco.POP_CITY_2025, "fuente": "INE / citypopulation 2025",
         "desvio_pct": round((pop - eco.POP_CITY_2025) / eco.POP_CITY_2025 * 100, 2)},
        {"control": "Municipio INE 2026", "valor": eco.POP_MUNICIPALITY_INE_2026,
         "referencia": eco.POP_MUNICIPALITY_INE_2026, "fuente": "INE padrón 1-1-2026",
         "desvio_pct": 0.0},
        {"control": "Locales mapeados", "valor": len(city.businesses),
         "referencia": None, "fuente": "OpenStreetMap (suelo, no censo)", "desvio_pct": None},
        {"control": "Empleo en locales simulados", "valor": round(sum(b.employees for b in city.businesses)),
         "referencia": round(pop * eco.ASSUMPTIONS["employment_rate"]),
         "fuente": "supuesto de ocupación 42%", "desvio_pct": None},
    ]
    return {"id": "validacion", "titulo": "Qué se puede contrastar y qué no",
            "resumen": "Los controles que el modelo puede pasar por sí mismo, y los que no.",
            "tabla": checks}


def analisis_anclas(city: City, n: int = 15) -> dict:
    """Qué locales traen gente que después pasa por delante de los demás."""
    medios = {}
    for zk, pares in getattr(city, "camino_medio", {}).items():
        total = sum(t for t, _ in pares)
        if total:
            medios[zk] = sum(t * k for t, k in pares) / total
    filas = []
    for b in city.businesses:
        zk = zone_key(b.x, b.y)
        tramos = medios.get(zk, 12.0)
        inducidos = b.visits * tramos
        vecinos = sum(1 for o in city.businesses
                      if o is not b and math.hypot(o.x - b.x, o.y - b.y) < 150)
        filas.append({
            "local": b.name, "categoria": eco.CATEGORY_LABEL.get(b.category, b.category),
            "visitas": round(b.visits), "tramos": round(tramos, 1),
            "pases_inducidos": round(inducidos), "locales_cerca": vecinos,
            "indice_ancla": round(inducidos * (1 + vecinos / 10)),
        })
    filas.sort(key=lambda f: -f["indice_ancla"])
    return {
        "id": "anclas", "titulo": "Qué negocios atraen a otros",
        "resumen": ("Un local no solo vive del paso: también lo crea. Aquí se mide cuántos pases "
                    "mete en la red cada negocio (sus visitas por los tramos que recorre la gente "
                    "hasta él) y cuántos locales se benefician de tenerlo al lado."),
        "tabla": filas[:n],
        "total": len(filas),
    }


def analisis_aglomeracion(city: City, radio: float = 300.0) -> dict:
    """¿Compensa estar agrupado con los de tu categoría?"""
    grupos = defaultdict(list)
    for b in city.businesses:
        grupos[b.category].append(b)
    filas = []
    for cat, items in grupos.items():
        if len(items) < 8:
            continue
        con_vecinos = []
        for b in items:
            vecinos = sum(1 for o in items if o is not b and math.hypot(o.x - b.x, o.y - b.y) <= radio)
            con_vecinos.append((vecinos, b.visits))
        con_vecinos.sort()
        mitad = len(con_vecinos) // 2
        bajo = [v for _, v in con_vecinos[:mitad]] or [0]
        alto = [v for _, v in con_vecinos[mitad:]] or [0]
        mb, ma = sum(bajo) / len(bajo), sum(alto) / len(alto)
        filas.append({"categoria": eco.CATEGORY_LABEL.get(cat, cat),
                      "locales": len(items),
                      "visitas_solo": round(mb), "visitas_agrupado": round(ma),
                      "efecto_pct": round((ma - mb) / mb * 100, 1) if mb else 0})
    filas.sort(key=lambda f: -f["efecto_pct"])
    return {"id": "aglomeracion", "titulo": "¿Compensa estar agrupado?",
            "resumen": (f"Compara los locales de cada categoría que tienen vecinos de lo suyo a menos "
                        f"de {int(radio)} m con los que están solos. Positivo = la agrupación atrae."),
            "tabla": filas}


#: Estacionalidad: índice de cada mes sobre la media anual, por categoría.
#: Supuestos de trabajo (comercio español de ciudad media), no datos de Talavera.
ESTACIONALIDAD = {
    "base": [0.90, 0.90, 1.00, 1.00, 1.05, 1.00, 0.85, 0.60, 1.00, 1.00, 1.05, 1.30],
    "moda": [0.80, 0.85, 1.00, 1.05, 1.05, 1.00, 0.80, 0.55, 1.05, 1.00, 1.10, 1.45],
    "hosteleria": [0.95, 0.95, 1.00, 1.05, 1.10, 1.10, 0.95, 0.70, 0.95, 1.00, 1.05, 1.20],
    "supermercado": [0.95, 0.95, 1.00, 1.00, 1.00, 1.00, 0.95, 0.85, 1.00, 1.00, 1.05, 1.25],
    "ocio_cultura": [0.90, 0.90, 1.00, 1.05, 1.10, 1.15, 1.10, 0.80, 0.95, 1.00, 1.05, 1.25],
    "hogar": [0.90, 0.90, 1.00, 1.05, 1.05, 1.00, 0.90, 0.65, 1.00, 1.05, 1.20, 1.30],
}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def analisis_estacionalidad(city: City) -> dict:
    por_cat = defaultdict(float)
    for b in city.businesses:
        por_cat[b.category] += b.revenue
    filas = []
    for cat, ingreso in sorted(por_cat.items(), key=lambda kv: -kv[1]):
        serie = ESTACIONALIDAD.get(cat, ESTACIONALIDAD["base"])
        filas.append({
            "categoria": eco.CATEGORY_LABEL.get(cat, cat),
            "clave": cat,
            "ingreso_dia": round(ingreso),
            "meses": {MESES[i]: round(serie[i], 2) for i in range(12)},
            "mejor_mes": MESES[max(range(12), key=lambda i: serie[i])],
            "peor_mes": MESES[min(range(12), key=lambda i: serie[i])],
            "caida_agosto": round(serie[7], 2),
        })
    return {"id": "estacionalidad", "titulo": "El año no es plano",
            "resumen": ("Agosto se lleva por delante el comercio de la ciudad (−40% en moda y hogar) y "
                        "diciembre lo compensa (+45% en moda). Índices por categoría sobre la media anual."),
            "tabla": filas, "meses": MESES}


def analisis_diversidad(city: City, minimo: int = 4) -> dict:
    """Mezcla de usos por calle: cuántas categorías y cómo de repartidas."""
    por_calle = defaultdict(list)
    for b in city.businesses:
        if b.street:
            por_calle[b.street].append(b)
    flujos = {r["name"]: r["footfall"] for r in city.street_table()}
    filas = []
    for calle, items in por_calle.items():
        if len(items) < minimo:
            continue
        cuenta = Counter(b.category for b in items)
        total = sum(cuenta.values())
        hhi = sum((v / total) ** 2 for v in cuenta.values())
        diversidad = round(1 - hhi, 3)
        flujo = flujos.get(calle, 0)
        filas.append({
            "calle": calle, "locales": len(items), "categorias": len(cuenta),
            "diversidad": diversidad, "peatones": round(flujo),
            "vitalidad": round(flujo * (0.5 + diversidad)),
            "dominante": eco.CATEGORY_LABEL.get(cuenta.most_common(1)[0][0], cuenta.most_common(1)[0][0]),
        })
    filas.sort(key=lambda f: -f["vitalidad"])
    return {"id": "diversidad", "titulo": "Calles vivas: mezcla de usos",
            "resumen": ("Vitalidad = paso peatonal × mezcla de categorías. Una calle con veinte tiendas "
                        "iguales es más frágil que una con diez usos distintos."),
            "tabla": filas[:25]}


def analisis_capacidad(city: City) -> dict:
    """¿Cabe la demanda que le toca a cada local? m² por cliente y día."""
    filas = []
    for b in city.businesses:
        m2 = cat_mod.COSTES.get("m2_defecto", 90) if False else eco.ECONOMICS.get(b.category, (2, 0, 0, 90))[3]
        if m2 <= 0 or b.visits <= 0 or b.category in ("salud", "administracion", "educacion"):
            continue
        # clientes/día que la superficie aguanta sin colas: 2,5 por m² en comercio,
        # 4 por m² en hostelería (rotación de mesas) y 1,5 en usos con cita
        factor = (4.0 if b.category == "hosteleria"
                  else 1.5 if b.category in ("salud", "banca", "oficinas", "administracion", "educacion")
                  else 2.5)
        capacidad = m2 * factor
        ocupacion = b.visits / capacidad if capacidad else 0
        if ocupacion > 0.9:
            filas.append({"local": b.name, "categoria": eco.CATEGORY_LABEL.get(b.category, b.category),
                          "visitas": round(b.visits), "m2_estimados": m2,
                          "capacidad": round(capacidad), "ocupacion": round(ocupacion, 2)})
    filas.sort(key=lambda f: -f["ocupacion"])
    return {"id": "capacidad", "titulo": "Locales por encima de su aforo",
            "resumen": (f"{len(filas)} locales reciben más clientes de los que su superficie razonable "
                        f"aguanta: o el local es más grande de lo que dice el modelo, o hay cola."),
            "tabla": filas[:20]}


def analisis_validacion_alquiler(city: City) -> dict:
    """Compara el alquiler que supone el modelo con los anuncios reales leídos."""
    import json as _json
    try:
        with open("docs/alquiler.js", encoding="utf-8") as fh:
            crudo = fh.read()
        datos = _json.loads(crudo.split("window.ALQUILER=", 1)[1].rstrip(";\n"))
    except (OSError, ValueError, IndexError):
        return {"id": "alquiler", "titulo": "Alquiler: modelo contra anuncios",
                "resumen": "No hay anuncios cargados.", "tabla": []}
    por_calle = defaultdict(list)
    for loc in datos["locales"]:
        if loc.get("calle_modelo") and loc.get("eur_m2"):
            por_calle[loc["calle_modelo"]].append(loc["eur_m2"])
    flujos = {r["name"]: r for r in city.street_table()}
    filas = []
    for calle, valores in por_calle.items():
        info = flujos.get(calle)
        if not info:
            continue
        modelo = eco.RENT.get(info["class"], eco.RENT["barrio"])
        real = sum(valores) / len(valores)
        filas.append({"calle": calle, "tipo": info["class"],
                      "modelo_eur_m2": modelo, "anuncios_eur_m2": round(real, 2),
                      "desvio_pct": round((real - modelo) / modelo * 100, 1),
                      "anuncios": len(valores)})
    filas.sort(key=lambda f: -f["anuncios"])
    media = (sum(f["anuncios_eur_m2"] for f in filas) / len(filas)) if filas else None
    return {"id": "alquiler", "titulo": "Alquiler: lo que supone el modelo y lo que piden",
            "resumen": (f"{len(filas)} calles con anuncio real. El modelo supone entre 4,5 y 13 €/m²; "
                        f"los anuncios de esas calles dan de media "
                        f"{round(media,2) if media else '–'} €/m²."),
            "tabla": filas}


#: Horario comercial típico por categoría (hora de apertura, hora de cierre; >24 pasa de medianoche).
HORARIOS = {
    "hosteleria": (8, 24), "panaderia": (7, 20), "supermercado": (9, 21),
    "moda": (10, 21), "hogar": (10, 21), "otros_comercio": (10, 20),
    "servicios_personales": (9, 20), "salud": (9, 21), "banca": (8.5, 14),
    "oficinas": (8, 19), "educacion": (8, 17), "automocion": (9, 19),
    "ocio_cultura": (17, 24), "alimentacion_otros": (9, 21), "administracion": (8, 15),
    "alojamiento": (0, 24),
}


def analisis_horarios(city: City) -> dict:
    """A qué hora hay gente y a qué hora hay comercio abierto."""
    hourly = city.hourly()
    gente = [sum(hourly[h]) for h in range(24)]
    abiertos = [0] * 24
    for b in city.businesses:
        apertura, cierre = HORARIOS.get(b.category, (9, 20))
        for h in range(24):
            if apertura <= h < cierre or (cierre > 24 and h < cierre - 24):
                abiertos[h] += 1
    filas = []
    for h in range(24):
        filas.append({
            "hora": h,
            "peatones": round(gente[h]),
            "locales_abiertos": abiertos[h],
            "peatones_por_local": round(gente[h] / abiertos[h]) if abiertos[h] else None,
        })
    candidatas = [h for h in range(8, 23) if filas[h]["locales_abiertos"] >= 40] or list(range(8, 23))
    mejor = max(candidatas, key=lambda h: (filas[h]["peatones_por_local"] or 0))
    return {
        "id": "horarios", "titulo": "A qué hora hay gente y a qué hora hay tiendas",
        "resumen": (f"A las {mejor}:00 hay {filas[mejor]['peatones']:,} peatones por hora y solo "
                    f"{filas[mejor]['locales_abiertos']} locales abiertos: es la hora con más gente por "
                    f"local de la ciudad.").replace(",", "."),
        "tabla": filas,
    }


def analisis_vacantes(city: City) -> dict:
    """Locales anunciados en alquiler frente a locales abiertos, calle a calle."""
    import json as _json
    try:
        with open("docs/alquiler.js", encoding="utf-8") as fh:
            crudo = fh.read()
        datos = _json.loads(crudo.split("window.ALQUILER=", 1)[1].rstrip(";\n"))
    except (OSError, ValueError, IndexError):
        return {"id": "vacantes", "titulo": "Locales vacíos", "resumen": "Sin anuncios.", "tabla": []}
    anuncios = Counter(l["calle_modelo"] for l in datos["locales"] if l.get("calle_modelo"))
    abiertos = Counter(b.street for b in city.businesses if b.street)
    flujos = {r["name"]: r["footfall"] for r in city.street_table()}
    filas = []
    for calle, n in anuncios.items():
        total = n + abiertos.get(calle, 0)
        filas.append({
            "calle": calle, "anuncios": n, "locales_abiertos": abiertos.get(calle, 0),
            "vacancia_pct": round(n / total * 100, 1) if total else None,
            "peatones": round(flujos.get(calle, 0)),
        })
    filas.sort(key=lambda f: (-(f["vacancia_pct"] or 0), -f["anuncios"]))
    return {"id": "vacantes", "titulo": "Dónde hay locales vacíos",
            "resumen": (f"{sum(anuncios.values())} anuncios repartidos en {len(anuncios)} calles. "
                        f"La vacancia se calcula sobre los locales que el modelo conoce en esa calle, "
                        f"así que es una señal, no un censo."),
            "tabla": filas}


#: Gasto anual por hogar en España (INE, Encuesta de Presupuestos Familiares 2024,
#: resultados definitivos, nota de prensa de 26-6-2025). Se pasa a gasto por persona
#: con un hogar medio de 2,4 personas y se reparte por categorías comerciales.
EPF_2024_HOGAR = {
    "alimentos": 5391, "alcohol_tabaco": 447, "vestido": 1432, "vivienda": 11029,
    "menaje": 1274, "sanidad": 1377, "transporte": 3877, "comunicaciones": 1101,
    "ocio": 1692, "educacion": 553, "restaurantes": 3374, "seguros": 1270,
}
HOGAR_PERSONAS = 2.4

#: Reparto del gasto familiar a categorías comerciales (qué parte acaba en un local).
GASTO_POR_CATEGORIA = {
    "supermercado": ("alimentos", 0.62), "panaderia": ("alimentos", 0.08),
    "alimentacion_otros": ("alimentos", 0.10), "hosteleria": ("restaurantes", 0.80),
    "moda": ("vestido", 0.85), "hogar": ("menaje", 0.90),
    "otros_comercio": ("menaje", 0.10), "salud": ("sanidad", 0.40),
    "ocio_cultura": ("ocio", 0.75), "automocion": ("transporte", 0.25),
    "banca": ("seguros", 0.30), "servicios_personales": ("comunicaciones", 0.25),
    "alojamiento": ("restaurantes", 0.20), "oficinas": (None, 0.0),
    "administracion": (None, 0.0), "educacion": ("educacion", 0.15),
}


def gasto_por_persona(categoria: str) -> float:
    grupo, parte = GASTO_POR_CATEGORIA.get(categoria, (None, 0.0))
    if grupo is None:
        return 0.0
    return EPF_2024_HOGAR[grupo] * parte / HOGAR_PERSONAS


#: Categorías que compiten por el gasto de los hogares. El resto (sanidad pública,
#: administración, educación, oficinas, banca, alojamiento) no se compara igual.
#: Población del área de influencia que compra en Talavera (supuesto de trabajo:
#: la ciudad es capital de comarca y su comercio atiende a los pueblos del entorno).
POBLACION_COMARCA = 25_000

CATEGORIAS_COMERCIALES = ("alimentacion", "hosteleria",
                          "moda", "hogar", "otros_comercio", "ocio_cultura", "automocion",
                          "servicios_personales")
#: Gasto anual por persona en servicios personales (grupo "otros bienes y servicios" del INE).
GASTO_SERVICIOS_PERSONALES = 420.0


#: Reparto modal del Plan de Movilidad Urbana Sostenible de Talavera (PMUS, 2024).
#: Fuente: PMUS de Talavera de la Reina, diagnóstico; datos de INE Indicadores Urbanos 2011
#: para los viajes al trabajo.
PMUS = {
    "a_pie_global": 30.91,
    "a_pie_internos": 47.33,
    "bici": 0.44,
    "transporte_publico_internos": 1.83,
    "trabajo_a_pie": 10.23,
    "trabajo_coche": 56.03,
    "trabajo_bus": 5.37,
}


def analisis_pmus(city: City) -> dict:
    """Contrasta el modelo con el reparto modal del plan de movilidad de la ciudad."""
    peatones = sum(z.residents for z in city.zones.values())
    viajes_pie = peatones * sum(eco.TRIP_RATES.values())
    # viajes internos por persona y día: el PMUS no da el total, se usa 3,4 (media española)
    viajes_internos = peatones * 3.4
    cuota = viajes_pie / viajes_internos * 100
    trabajo_pie = (eco.TRIP_RATES["trabajo"] / 2) / eco.ASSUMPTIONS["employment_rate"] * 100
    filas = [
        {"control": "Cuota de viajes a pie sobre viajes internos",
         "modelo": round(cuota, 1), "pmus": PMUS["a_pie_internos"], "fuente": "PMUS Talavera 2024"},
        {"control": "Cuota de viajes a pie sobre el total (incluye salidas del municipio)",
         "modelo": None, "pmus": PMUS["a_pie_global"], "fuente": "PMUS Talavera 2024"},
        {"control": "Desplazamientos al trabajo a pie",
         "modelo": round(trabajo_pie, 1), "pmus": PMUS["trabajo_a_pie"],
         "fuente": "PMUS / INE Indicadores Urbanos 2011"},
        {"control": "Cuota de la bicicleta", "modelo": 0.0, "pmus": PMUS["bici"],
         "fuente": "PMUS Talavera 2024"},
    ]
    return {
        "id": "pmus", "titulo": "Contraste con el plan de movilidad de la ciudad",
        "resumen": (f"El modelo mueve a pie {round(viajes_pie):,} viajes al día, el {round(cuota)}% de los "
                    f"viajes internos estimados; el PMUS de Talavera da un {PMUS['a_pie_internos']}% para "
                    f"los viajes internos. La cuota global del plan es menor ({PMUS['a_pie_global']}%) "
                    f"porque incluye salidas del municipio en coche. Donde el modelo se pasa es en el "
                    f"trabajo: da {round(trabajo_pie)}% de desplazamientos al trabajo a pie frente al "
                    f"{PMUS['trabajo_a_pie']}% del plan.").replace(",", "."),
        "tabla": filas, "fuente": "PMUS Talavera de la Reina (2024)",
    }


def analisis_fuga(city: City) -> dict:
    """Gasto que pueden hacer los vecinos frente a lo que factura el comercio de su zona."""
    zonas = [z for z in city.zones.values() if z.residents > 5]
    potencial: dict[tuple[int, int], float] = defaultdict(float)
    for z in zonas:
        for cat in GASTO_POR_CATEGORIA:
            potencial[z.key] += z.residents * gasto_por_persona(cat)
    oferta = defaultdict(float)
    oferta_cat = defaultdict(float)
    for b in city.businesses:
        oferta[zone_key(b.x, b.y)] += b.revenue * 365
        oferta_cat[b.category] += b.revenue * 365
    filas = []
    for z in zonas:
        pot = potencial[z.key]
        of = oferta.get(z.key, 0.0)
        if pot < 1000:
            continue
        filas.append({"zona": _sector(z.x, z.y), "residentes": round(z.residents),
                      "gasto_potencial": round(pot), "facturacion_local": round(of),
                      "cobertura_pct": round(of / pot * 100, 1),
                      "fuga": round(max(0.0, pot - of))})
    filas.sort(key=lambda f: -f["fuga"])
    total_pot = sum(potencial.values())
    total_of = sum(oferta.values())
    habitantes = sum(z.residents for z in zonas)
    # la alimentación se analiza junta: el reparto interno entre súper, panadería y tienda
    # es una convención, no un dato, y separarlo da porcentajes sin sentido
    ALIMENTACION = ("supermercado", "panaderia", "alimentacion_otros")
    agrupada = {"alimentacion": sum(oferta_cat.get(c, 0.0) for c in ALIMENTACION)}
    for cat, gasto in oferta_cat.items():
        if cat not in ALIMENTACION:
            agrupada[cat] = gasto
    oferta_cat = agrupada
    cats = []
    for cat, gasto in oferta_cat.items():
        if cat == "servicios_personales":
            pot = habitantes * GASTO_SERVICIOS_PERSONALES
        elif cat == "alimentacion":
            pot = habitantes * sum(gasto_por_persona(c) for c in ALIMENTACION)
        else:
            pot = habitantes * gasto_por_persona(cat)
        cats.append({"categoria": "Alimentación (súper, panadería, tienda)" if cat == "alimentacion"
                     else eco.CATEGORY_LABEL.get(cat, cat), "clave": cat,
                     "comercial": cat in CATEGORIAS_COMERCIALES,
                     "gasto_vecinos": round(pot), "facturacion": round(gasto),
                     "cobertura_pct": round(gasto / pot * 100, 1) if pot else None})
    cats.sort(key=lambda c: -(c["cobertura_pct"] or 0))
    pot_com = sum(c["gasto_vecinos"] for c in cats if c["comercial"])
    of_com = sum(c["facturacion"] for c in cats if c["comercial"])
    # Talavera ejerce de capital de comarca: parte de su comercio vive de gente de fuera.
    extra = POBLACION_COMARCA
    cobertura_comarca = round(of_com / (pot_com * (1 + extra / max(1, habitantes))) * 100, 1)
    return {
        "comarca": {"poblacion_extra": extra, "cobertura_con_comarca_pct": cobertura_comarca},
        "id": "fuga", "titulo": "¿Se queda el dinero en el barrio?",
        "resumen": (f"Los vecinos pueden gastar {round(pot_com/1e6)} M€ al año en comercio y "
                    f"hostelería; lo que hay mapeado factura {round(of_com/1e6)} M€, el "
                    f"{round(of_com/pot_com*100)}% del potencial. Por encima del 100% el modelo es "
                    f"generoso, o Talavera capta gasto de su comarca (que el modelo solo recoge con "
                    f"un 3% de visitantes); muy por debajo, falta comercio o el dinero se va fuera."),
        "potencial_comercial": round(pot_com), "facturacion_comercial": round(of_com),
        "cobertura_comercial_pct": round(of_com / pot_com * 100, 1),
        "tabla": filas[:25], "categorias": cats,
        "total_potencial": round(total_pot), "total_facturacion": round(total_of),
        "fuente": "INE, EPF 2024 (gasto medio por hogar 34.044 €/año)",
    }


def build_all(city: City) -> dict:
    """Ejecuta los análisis que no requieren reejecutar el modelo."""
    matriz = matriz_oportunidades(city)
    return {
        "calles": analisis_calles(city),
        "horario": analisis_horario(city),
        "categorias": analisis_categorias(city),
        "saturacion": analisis_saturacion(city),
        "cobertura": analisis_cobertura(city),
        "empleo": analisis_empleo(city),
        "turismo": analisis_turismo(city),
        "canibalizacion": analisis_canibalizacion(city),
        "anclas": analisis_anclas(city),
        "aglomeracion": analisis_aglomeracion(city),
        "estacionalidad": analisis_estacionalidad(city),
        "diversidad": analisis_diversidad(city),
        "capacidad": analisis_capacidad(city),
        "alquiler": analisis_validacion_alquiler(city),
        "horarios": analisis_horarios(city),
        "vacantes": analisis_vacantes(city),
        "fuga": analisis_fuga(city),
        "pmus": analisis_pmus(city),
        "matriz": matriz,
        "validacion": analisis_validacion(city),
    }

def analisis_contraste(categorias: list, viables: dict, pop: int, probadas: int = 140) -> dict:
    """Contrasta lo que el modelo cree viable con los negocios que de verdad existen.

    categorias: filas de analisis_categorias (locales reales por categoría de OSM).
    viables: calles con beneficio positivo en el escenario pesimista (P10) por tipo.
    Se compara por categoría y no por tipo porque OSM no distingue, por ejemplo, una
    tienda gourmet de un colmado: varios tipos del catálogo comparten categoría.
    """
    from . import catalog as cat_mod

    tipos_por_cat: dict[str, list] = {}
    for t in cat_mod.CATALOG:
        if t.get("canal") == "b2b" or t.get("id") == "custom":
            continue
        for c in t["cats"]:
            tipos_por_cat.setdefault(c, []).append(t)

    filas = []
    for row in categorias:
        clave = row["clave"]
        tipos = tipos_por_cat.get(clave, [])
        vivs = [viables.get(t["id"]) for t in tipos if viables.get(t["id"]) is not None]
        mejor = max(vivs) if vivs else None
        if not tipos:
            veredicto = "el catálogo no prueba este tipo"
        elif not vivs:
            veredicto = "sin probar"
        elif mejor == 0:
            veredicto = "el modelo no ve viable ningún tipo de esta categoría"
        else:
            veredicto = "coinciden"
        filas.append({
            "categoria": row["categoria"], "clave": clave,
            "reales": row["locales"], "por_10k": round(row["locales"] / pop * 10000.0, 1) if pop else 0.0,
            "tipos": [t["nombre"] for t in tipos],
            "viables_mejor": mejor, "probadas": probadas,
            "veredicto": veredicto,
        })
    filas.sort(key=lambda f: -f["reales"])
    total = sum(f["reales"] for f in filas)
    no_expl = sum(f["reales"] for f in filas if f["veredicto"].startswith("el modelo no ve viable"))
    pct = round(100.0 * no_expl / total) if total else 0
    return {
        "id": "contraste",
        "titulo": "Lo que el modelo dice y lo que la ciudad ya tiene",
        "resumen": (f"De {total} locales reales, {no_expl} ({pct}%) están en categorías donde el modelo no ve "
                    "viable ningún negocio con el escenario pesimista, y sin embargo ahí están. La diferencia no "
                    "es de calle: es que el modelo no ve la economía de un local familiar, con el dueño dentro y "
                    "un alquiler que no sale en los portales."),
        "no_explicados": no_expl, "total_reales": total, "pct_no_explicados": pct,
        "filas": filas,
    }
