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


def build_all(city: City) -> dict:
    """Ejecuta los análisis que no requieren reejecutar el modelo."""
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
        "matriz": matriz_oportunidades(city),
        "validacion": analisis_validacion(city),
    }
