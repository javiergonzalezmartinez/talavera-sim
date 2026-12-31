"""Análisis profundo sobre la ciudad simulada.

Cada función devuelve un bloque con título, resumen, tabla y, si toca, serie para
pintar. Todo sale del mismo modelo: no hay cifras escritas a mano.
"""
from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict

from . import catalog as cat_mod
from . import censo, datos, export, sectores
from . import economics as eco
from .dataset import cargar
from .geo import polygon_area
from .mercado import Mercado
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


def ventas(city: City) -> dict[str, float]:
    """Lo que vende al año cada local, por su tamaño, su sitio y su competencia (a pie y en coche)."""
    if not hasattr(city, "_ventas"):
        city._ventas = Mercado(city).ventas_actuales(city)
    return city._ventas


def miles(n: float) -> str:
    """Número entero con puntos de millar, sin tocar las comas del resto de la frase."""
    return f"{round(n):,}".replace(",", ".")


def _coma(n: float, dec: int = 1) -> str:
    return f"{n:.{dec}f}".replace(".", ",")


def totals(city: City) -> dict:
    seg = city.seg_daily
    return {
        "pases": sum(seg.values()),
        "viajes": sum(sum(v.values()) for v in city.seg_flow.values()),
        "visitas": sum(b.visits for b in city.businesses),
        "facturacion": sum(city.ventas_ano(b) for b in city.businesses),
        "empleo": sum(b.employees for b in city.businesses),
        "negocios": len(city.businesses),
        "poblacion": sum(z.residents for z in city.zones.values()),
    }


# ---------------------------------------------------------------- escenarios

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
    return cargar()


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
        for cat, emp, sector in [("supermercado", 150, "supermercado"), ("moda", 100, "ropa"), ("hogar", 30, "muebles"),
                                 ("hosteleria", 60, "restaurante"), ("ocio_cultura", 12, "gimnasio"),
                                 ("otros_comercio", 20, "otro_comercio")]:
            b = eco.Business(id=f"nuevo-{cat}", name=f"Centro comercial · {cat}", category=cat,
                             osm_kind="shop", osm_value=cat, lat=0, lon=0, x=x, y=y,
                             employees=float(emp), sector=sector)
            b.street = "Centro comercial (nuevo)"
            c.businesses.append(b)
            _zone_at(c, x, y).businesses.append(len(c.businesses) - 1)
        for z in c.zones.values():
            z.jobs = sum(c.businesses[i].employees for i in z.businesses)
    return scenario(city, "Otro centro comercial como Los Alfares, en el polígono", mutate)


def nuevo_barrio(x: float, y: float, habitantes: int = 5000) -> dict:
    city = _fresh()

    def mutate(c):
        _zone_at(c, x, y).residents += habitantes
    return scenario(city, f"Nuevo barrio de {miles(habitantes)} habitantes en el norte", mutate)


def dia_de_lluvia() -> dict:
    return scenario(_fresh(), "Día de lluvia (paso peatonal ×0,72)", weather=0.72)


def domingo_comercial() -> dict:
    city = _fresh()
    # un domingo normal, pero comprando como un sábado
    rates = {**export.SUNDAY_RATES, **{k: export.WEEKEND_RATES[k] for k in ("compra_diaria", "compra_ocio", "servicios")}}
    return scenario(city, "Domingo con comercio abierto", rates=rates, visitor_share=export.FUERA["sabado"])


def sin_turismo() -> dict:
    return scenario(_fresh(), "Sin visitantes de fuera (solo residentes)", visitor_share=0.0)


def mas_comarca() -> dict:
    """Viene el doble de gente de los pueblos."""
    n = datos.VIENEN["laborable"]
    return scenario(_fresh(), f"La comarca viene el doble ({miles(n)} visitas más al día)",
                    visitor_share=eco.ASSUMPTIONS["visitor_share"] + n * datos.A_PIE / eco.POP_CITY_2025)


def _parque_grande(city: City) -> tuple[float, float]:
    """Centro del parque urbano más grande: sitio natural para un mercadillo."""
    import json as _json
    parques = []
    try:
        with open("raw/osm_water.json", encoding="utf-8") as fh:
            for el in _json.load(fh)["elements"]:
                if (el.get("tags") or {}).get("leisure") == "park":
                    parques.append([city.proj.to_xy(p["lat"], p["lon"]) for p in el.get("geometry") or []])
    except OSError:
        parques = [f["p"] for f in (getattr(city, "capas", None) or {}).get("fondo", [])
                   if f["k"] == "parque"]
    mejor, mejor_area = None, 0.0
    for pts in parques:
        if len(pts) < 3:
            continue
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if math.hypot(cx, cy) > 1800:
            continue
        area = polygon_area(pts)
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
                             x=x + (i % 8) * 6, y=y + (i // 8) * 6, employees=2.0, sector="fruteria")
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
                    f"{miles(serie[pico])} pases por hora en toda la red."),
        "serie": serie,
        "pico_hora": pico,
        "pico_valor": serie[pico],
    }


def analisis_categorias(city: City) -> dict:
    agg = defaultdict(lambda: {"n": 0, "visitas": 0.0, "fact": 0.0, "empleo": 0.0, "con": 0})
    for b in city.businesses:
        a = agg[b.category]
        a["n"] += 1
        a["visitas"] += b.visits
        a["fact"] += ventas(city).get(b.id, 0.0)
        a["con"] += bool(b.sector)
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
            "facturacion_local": round(a["fact"] / a["con"]) if a["con"] else None,
            "empleo": round(a["empleo"]),
        })
    rows.sort(key=lambda r: -r["facturacion"])
    total = sum(r["facturacion"] for r in rows)
    return {"id": "categorias", "titulo": "El mapa comercial: qué hay y cuánto mueve",
            "resumen": f"{miles(sum(r['locales'] for r in rows))} locales de {len(rows)} categorías venden "
                       f"{round(total / 1e6)} M€ al año sin IVA. Lo que se gasta en cada actividad sale del INE; el tamaño de "
                       f"cada local, su sitio y los que tiene cerca reparten quién vende más y quién menos.",
            "tabla": rows}


def analisis_censo_locales(city: City) -> dict:
    """Locales del mapa (OSM y Overture) frente a los que tocan a Talavera según el INE."""
    hay = Counter(b.sector for b in city.businesses if b.sector)
    filas = [{"actividad": datos.INE["ventas_local"][k]["actividad"], "clave": k, "dibujados": hay.get(k, 0),
              "tocan": round(v), "ventas_local": round(sectores.VENTAS[k])} for k, v in sectores.LOCALES.items()]
    filas.sort(key=lambda f: -f["tocan"])
    tocan, dib = sum(f["tocan"] for f in filas), sum(f["dibujados"] for f in filas)
    bar = next(f for f in filas if f["clave"] == "bar")
    return {"id": "censo_locales", "titulo": "Los locales que faltan en el mapa",
            "resumen": (f"En el mapa hay {miles(dib)} locales de estas actividades, sumando OpenStreetMap y Overture Maps, y a "
                        f"una ciudad como Talavera le tocan unos {miles(tocan)}. Los que faltan también compiten: el "
                        f"simulador los reparte entre las calles comerciales y los barrios."),
            "ejemplo": (f"Ejemplo: de bares hay {bar['dibujados']} en el mapa. En Castilla-La Mancha hay "
                        f"{miles(datos.INE['ventas_local']['bar']['locales_clm'])} para {miles(datos.POB_CLM)} "
                        f"habitantes, así que a los {miles(datos.POB_MUNICIPIO)} de Talavera les tocan "
                        f"{bar['tocan']}."),
            "tabla": filas}


def analisis_censo(city: City) -> dict:
    """Vecinos por sección censal: el padrón frente a lo que salía solo con los edificios de OSM."""
    c = city.control_censo
    filas = [{"seccion": k, "vecinos": v["ine"], "con_edificios": v["edificios"], "renta": round(v["renta"]),
              "mayores_pct": v["mayores_pct"], "menores_pct": v["menores_pct"]} for k, v in c.items()]
    filas.sort(key=lambda f: -f["renta"])
    mal = sum(abs(f["vecinos"] - f["con_edificios"]) for f in filas) / 2
    total = sum(f["vecinos"] for f in filas)
    peor = max(filas, key=lambda f: f["con_edificios"] / f["vecinos"])
    return {"id": "censo", "titulo": "Quién vive en cada barrio",
            "resumen": (f"Con los edificios dibujados en OpenStreetMap, {miles(mal)} vecinos ({round(mal / total * 100)}%) "
                        f"caían en un barrio que no es el suyo. Ahora cada sección tiene los del INE, con su renta: "
                        f"de {miles(filas[-1]['renta'])} a {miles(filas[0]['renta'])} € netos por persona."),
            "ejemplo": (f"Ejemplo: en la sección {peor['seccion']} salían {miles(peor['con_edificios'])} vecinos y en "
                        f"su parte de la ciudad viven {miles(peor['vecinos'])}."),
            "tabla": filas, "mal_colocados_pct": round(mal / total * 100)}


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
            "resumen": "Cuántos locales de cada categoría hay dibujados por cada 1.000 vecinos.",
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
        "resumen": (f"Los locales simulados dan {miles(round(local))} empleos; la población ocupada "
                    f"estimada es de {miles(round(ocupados))}, así que buena parte del empleo está fuera "
                    f"del comercio y la hostelería."),
        "tabla": rows,
        "empleo_local": round(local),
        "poblacion_ocupada": round(ocupados),
        "ratio": round(local / max(1, ocupados), 2),
    }


def analisis_turismo(city: City) -> dict:
    """Quién viene de fuera, según los móviles (INE) y la comarca."""
    t, c = datos.TURISMO, datos.COMARCA
    dormidos = t["nacionales"]["total"] + t["extranjeros"]["total"]
    meses = [a + b for a, b in zip(t["nacionales"]["meses"], t["extranjeros"]["meses"])]
    alto, bajo = max(range(12), key=lambda i: meses[i]), min(range(12), key=lambda i: meses[i])
    pep = c["principales"][0]
    return {
        "id": "turismo", "titulo": "La gente de fuera",
        "resumen": (f"En 2025 durmieron en Talavera {miles(dormidos)} turistas, unos {miles(datos.TURISTAS_DIA)} al día. "
                    f"Pesa más la comarca: compra aquí lo mismo que {miles(c['equivalentes'])} vecinos más. El mes con más "
                    f"turistas es {MESES_LARGOS[alto]} ({miles(meses[alto])}) y el que menos, {MESES_LARGOS[bajo]} "
                    f"({miles(meses[bajo])}). Medido con móviles, un laborable vienen {miles(datos.VIENEN['laborable'])} "
                    f"personas de otros municipios a algo que no es trabajar; un domingo, {miles(datos.VIENEN['domingo'])}."),
        "vienen": datos.MOVILIDAD["origenes"][:8],
        "ejemplo": (f"Ejemplo: {pep['municipio']} tiene {miles(pep['habitantes'])} vecinos a {pep['km']} km. Por las tiendas "
                    f"que hay en Talavera y en los demás pueblos, hace aquí el {round(pep['cuota'] * 100)}% de sus compras: "
                    f"cuenta como {miles(pep['habitantes'] * pep['cuota'])} clientes más."),
        "meses": meses,
        "origen": [{"origen": k, "turistas": n} for k, n in t["nacionales"]["origen"][:6]],
        "extranjeros": [{"origen": k, "turistas": n} for k, n in t["extranjeros"]["origen"][:4]],
        "comarca": c["principales"][:12],
        "calles": [{"calle": r["name"], "peatones": round(r["footfall"])} for r in city.street_table()[:15]],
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
        "resumen": f"{miles(len(pares))} parejas de locales de la misma categoría a menos de {int(radio)} m.",
        "tabla": pares[:40],
        "total_pares": len(pares),
    }


def matriz_oportunidades(city: City, streets: int = 140, top: int = 4, mercado=None) -> dict:
    """Para cada tipo del catálogo, las mejores calles por lo que queda en un año normal (P50).

    Usa la misma cuenta y las mismas calles que el ranking, con todo el personal contratado.
    """
    from .recomendador import recomendador

    por_tipo: dict[str, list[dict]] = defaultdict(list)
    for r in recomendador(city, max_calles=streets, mercado=mercado):
        if not r.get("b2b"):
            por_tipo[r["id"]].append(r)
    canal = {t["id"]: t["canal"] for t in cat_mod.CATALOG}
    out = []
    for clave, filas in por_tipo.items():
        filas.sort(key=lambda r: -r["p50"])
        out.append({"tipo": filas[0]["tipo"], "id": clave, "canal": canal[clave],
                    "mejores": [{"calle": r["calle"], "clientes": r["clientes"], "ingresos": r["ingresos"],
                                 "beneficio": r["p50"], "sitio": r["sitio"], "tipo_calle": r["tipo_calle"]}
                                for r in filas[:top]],
                    "mejor_beneficio": filas[0]["p50"], "calle_top": filas[0]["calle"],
                    "peor_sitio": min(r["sitio"] for r in filas), "mejor_sitio": max(r["sitio"] for r in filas),
                    "cuantas_viables": sum(1 for r in filas if r["p50"] > 0),
                    "probadas": len(filas)})
    out.sort(key=lambda r: -r["mejor_beneficio"])
    n_calles = max((r["probadas"] for r in out), default=0)
    pan = next((r for r in out if r["id"] == "panaderia"), out[0])
    return {"id": "matriz", "titulo": "Qué negocio aguanta en cada calle",
            "resumen": (f"{len(out)} tipos de negocio probados en {n_calles} calles, con todo el personal contratado: "
                        f"{sum(1 for r in out if r['mejor_beneficio'] > 0)} de ellos encuentran al menos "
                        f"una calle donde salen las cuentas en un año normal."),
            "ejemplo": (f"Ejemplo: {pan['tipo'].lower()}. En la peor calle vendería el {round(pan['peor_sitio'] * 100)}% de "
                        f"lo que vende una media y en {pan['calle_top']}, el {round(pan['mejor_sitio'] * 100)}%."),
            "tabla": out}


def analisis_validacion(city: City, dentro: list[dict] | None = None) -> dict:
    """Cifras que el modelo no usa para calcular y con las que se puede comparar el resultado."""
    pop = sum(z.residents for z in city.zones.values())
    control = city.control_censo.values()
    checks = [
        {"control": "Vecinos de la ciudad", "valor": round(pop), "referencia": eco.POP_CITY_2025,
         "fuente": "citypopulation, con el padrón del INE de 2025", "independiente": False},
        {"control": "Secciones censales con sus vecinos", "valor": len(control), "referencia": 60,
         "fuente": "INE, Atlas de renta 2024 (62 menos las dos de las pedanías)", "independiente": False},
    ]
    hos = next((c for c in analisis_fuga(city)["categorias"] if c["clave"] == "hosteleria"), None)
    if hos:
        checks.append({"control": "Ventas de bares y restaurantes, con IVA (M€ al año)",
                       "valor": round(hos["sector_completo"] * 1.1 / 1e6), "referencia": round(hos["gasto_vecinos"] / 1e6),
                       "fuente": "lo que dicen gastar los vecinos, otra encuesta del INE", "independiente": True})
    fuera = datos.POB_MUNICIPIO - eco.POP_CITY_2025 + datos.COMPRADORES_COMARCA
    checks.append({"control": "Compras que hace la gente de fuera (%)", "valor": round(100 * fuera / (fuera + eco.POP_CITY_2025)),
                   "referencia": round(datos.MOVILIDAD["peso_fuera"] * 100),
                   "fuente": "visitas de fuera medidas con móviles, basado en datos abiertos MITMA", "independiente": True})
    vende = defaultdict(float)
    for b in city.businesses:
        vende[censo.distrito(b.x, b.y)] += ventas(city).get(b.id, 0.0)
    for cod, nombre in (("02", "centro y este"), ("01", "sur"), ("03", "norte"), ("04", "oeste")):
        checks.append({"control": f"Parte de las ventas en el distrito {int(cod)}, {nombre} (%)",
                       "valor": round(100 * vende[cod] / sum(vende.values())),
                       "referencia": round(100 * datos.MOVILIDAD["distritos"][cod]),
                       "fuente": "visitas que no son por trabajo, basado en datos abiertos MITMA", "independiente": True})
    if dentro:
        caf = [r["prob_perdida"] for r in dentro if r["id"] == "cafeteria"]
        tienda = [r["prob_perdida"] for r in dentro if r["id"] == "libreria"]
        s = datos.INE["supervivencia"]
        checks += [
            {"control": "Riesgo anual de una cafetería (%)", "valor": round(statistics.median(caf) * 100),
             "referencia": round(cierre_anual(s["56"]) * 100), "fuente": "cierres al año en hostelería, INE",
             "independiente": True},
            {"control": "Riesgo anual de una librería (%)", "valor": round(statistics.median(tienda) * 100),
             "referencia": round(cierre_anual(s["47"]) * 100), "fuente": "cierres al año en comercio, INE",
             "independiente": True},
        ]
        t = cat_mod.CATALOG[0]
        medio = statistics.median(r["p50"] for r in dentro if r["id"] == "cafeteria") * 12
        checks.append({"control": "Lo que deja al año una cafetería media (€)", "valor": round(medio),
                       "referencia": round(t["real"]["excedente_pct"] * t["real"]["ventas_jornada"] * t["personal"]),
                       "fuente": "excedente de las microempresas de bares, INE", "independiente": True})
    return {"id": "validacion", "titulo": "Qué se puede contrastar y qué no",
            "resumen": ("Las filas independientes comparan un resultado del modelo con un dato que no se usó para calcularlo. "
                        "El paso de cada calle no se puede contrastar: no hay aforos públicos de peatones. En «Contar gente» "
                        "puedes hacerlo tú."),
            "tabla": checks}


def analisis_empresas() -> dict:
    """Sociedades nuevas del último año, según el registro mercantil."""
    e = datos.EMPRESAS
    top = [a for a in e["actividades"] if a["actividad"] != "Otras"]
    tienda = next((t for t in e["tiendas"] if t["calle"]), None)
    return {"id": "empresas", "titulo": "Empresas que han nacido este año",
            "resumen": (f"En doce meses se han creado {miles(e['nacen'])} sociedades con domicilio en Talavera. Lo que más, "
                        f"{top[0]['actividad'].lower()} ({top[0]['nacen']}) y {top[1]['actividad'].lower()} ({top[1]['nacen']}). "
                        f"Faltan los autónomos, que no pasan por el registro, y los cierres, porque el boletín no dice dónde "
                        f"estaba la empresa."),
            "ejemplo": (f"Ejemplo: la última de cara al público con calle conocida es de {tienda['actividad'].lower()}, en "
                        f"{tienda['calle']}." if tienda else ""),
            "tabla": e["actividades"], "calles": e["calles"], "tiendas": [t for t in e["tiendas"] if t["calle"]][:12],
            "fuente": "BORME"}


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


MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "octubre", "noviembre", "diciembre"]
#: Serie del INE de cada categoría. Las que no están no tienen índice mensual oficial.
SERIE = {"supermercado": "super", "panaderia": "alimentacion", "alimentacion_otros": "alimentacion",
         "moda": "otros", "hogar": "hogar", "otros_comercio": "otros", "hosteleria": "hosteleria",
         "salud": "otros", "oficinas": "profesional"}


def analisis_estacionalidad(city: City) -> dict:
    """Ventas de cada mes sobre la media del año: índices del INE de 2023 a 2025 para la región."""
    por_cat = defaultdict(float)
    for b in city.businesses:
        por_cat[b.category] += ventas(city).get(b.id, 0.0)
    filas = []
    for cat, vende in sorted(por_cat.items(), key=lambda kv: -kv[1]):
        if cat not in SERIE or not vende:
            continue
        serie = datos.estacionalidad(SERIE[cat])
        filas.append({
            "categoria": eco.CATEGORY_LABEL.get(cat, cat), "clave": cat, "ventas_mes": round(vende / 12),
            "meses": {MESES[i]: serie[i] for i in range(12)},
            "mejor_mes": MESES[max(range(12), key=lambda i: serie[i])], "mejor": max(serie),
            "peor_mes": MESES[min(range(12), key=lambda i: serie[i])], "peor": min(serie),
            "agosto": serie[7],
        })
    h, m = datos.estacionalidad("hosteleria"), datos.estacionalidad("otros")
    mes = lambda s, f: MESES_LARGOS[s.index(f(s))]  # noqa: E731
    signo = lambda v: f"{'+' if v >= 1 else '−'}{abs(round((v - 1) * 100))}%"  # noqa: E731
    return {"id": "estacionalidad", "titulo": "El año no es plano",
            "resumen": (f"La hostelería va de {signo(min(h))} en {mes(h, min)} a {signo(max(h))} en {mes(h, max)}, comparada con un mes "
                        f"medio. La moda y muchas otras tiendas se la juegan en diciembre ({signo(m[11])}) y en agosto bajan "
                        f"un {abs(round((m[7] - 1) * 100))}%."),
            "ejemplo": (f"Ejemplo: una tienda que vende 15.000 € en un mes medio hace "
                        f"{miles(15000 * m[11])} € en diciembre y {miles(15000 * m[7])} € en agosto."),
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
        m2 = eco.ECONOMICS.get(b.category, (2, 90))[1]
        if m2 <= 0 or b.visits <= 0 or b.category in ("salud", "administracion", "educacion"):
            continue
        # clientes/día que la superficie aguanta sin colas: 2,5 por m² en comercio,
        # 4 por m² en hostelería (rotación de mesas) y 1,5 en usos con cita
        factor = (4.0 if b.category == "hosteleria"
                  else 1.5 if b.category in ("salud", "banca", "oficinas", "administracion", "educacion")
                  else 2.5)
        capacidad = m2 * factor
        clientes = b.visits / datos.A_PIE   # las visitas del modelo son a pie; faltan los que van en coche
        ocupacion = clientes / capacidad if capacidad else 0
        filas.append({"local": b.name, "categoria": eco.CATEGORY_LABEL.get(b.category, b.category),
                      "visitas": round(clientes), "m2_estimados": m2,
                      "capacidad": round(capacidad), "ocupacion": round(ocupacion, 2)})
    filas.sort(key=lambda f: -f["ocupacion"])
    llenos = sum(f["ocupacion"] > 0.9 for f in filas)
    return {"id": "capacidad", "titulo": "Los locales más llenos",
            "resumen": (f"Clientes de un día laborable frente a los que caben sin colas. "
                        f"{'Ninguno se queda' if not llenos else str(llenos) + ' se quedan'} sin sitio. Metros y aforo "
                        f"son los de un local corriente de su tipo, no los medidos en cada uno."),
            "tabla": filas[:20]}


def analisis_validacion_alquiler(city: City) -> dict:
    """Compara el alquiler que calcula el modelo con los anuncios reales leídos."""
    from .negocio import alquiler_m2
    import json as _json
    try:
        with open("docs/alquiler.js", encoding="utf-8") as fh:
            crudo = fh.read()
        anuncios = _json.loads(crudo.split("window.ALQUILER=", 1)[1].rstrip(";\n"))
    except (OSError, ValueError, IndexError):
        return {"id": "alquiler", "titulo": "Alquiler: modelo contra anuncios",
                "resumen": "No hay anuncios cargados.", "tabla": []}
    por_calle, metros = defaultdict(list), defaultdict(list)
    for loc in anuncios["locales"]:
        if loc.get("calle_modelo") and loc.get("eur_m2"):
            por_calle[loc["calle_modelo"]].append(loc["eur_m2"])
            metros[loc["calle_modelo"]].append(loc["m2"])
    flujos = {r["name"]: r for r in city.street_table()}
    filas = []
    for calle, valores in por_calle.items():
        info = flujos.get(calle)
        if not info:
            continue
        modelo = alquiler_m2(statistics.median(metros[calle]), info["footfall"])
        real = sum(valores) / len(valores)
        filas.append({"calle": calle, "tipo": info["class"],
                      "modelo_eur_m2": modelo, "anuncios_eur_m2": round(real, 2),
                      "desvio_pct": round((real - modelo) / modelo * 100, 1),
                      "anuncios": len(valores)})
    filas.sort(key=lambda f: -f["anuncios"])
    media = sum(f["anuncios_eur_m2"] for f in filas) / len(filas) if filas else 0.0
    error = statistics.median(abs(f["desvio_pct"]) for f in filas) if filas else 0.0
    a, b = alquiler_m2(60, 4000), alquiler_m2(200, 1000)
    return {"id": "alquiler", "titulo": "Alquiler: lo que calcula el modelo y lo que piden",
            "resumen": (f"{len(filas)} calles con anuncio real, a {_coma(media, 1)} €/m² de media. El alquiler del simulador "
                        f"sale de esos anuncios: baja cuantos más metros y sube con el paso. En la mitad de las calles se "
                        f"desvía menos de un {round(error)}%."),
            "ejemplo": (f"Ejemplo: un local de 60 m² en una calle con 4.000 peatones sale a {_coma(a, 2)} €/m² "
                        f"({miles(a * 60)} € al mes); uno de 200 m² con 1.000 peatones, a {_coma(b, 2)} €/m² "
                        f"({miles(b * 200)} €)."),
            "tabla": filas}


def analisis_horarios(city: City) -> dict:
    """A qué hora hay gente y a qué hora hay comercio abierto."""
    hourly = city.hourly()
    gente = [sum(hourly[h]) for h in range(24)]
    abiertos = [0] * 24
    for b in city.businesses:
        apertura, cierre, partido = cat_mod.horario_de(b.category, b.sector, b.osm_value, b.employees)
        for h in range(24):
            if (apertura <= h < cierre or (cierre > 24 and h < cierre - 24)) and not (partido and 14 <= h < 17):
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
        "resumen": (f"A las {mejor}:00 hay {miles(filas[mejor]['peatones'])} peatones por hora y solo "
                    f"{filas[mejor]['locales_abiertos']} locales abiertos: es la hora con más gente por "
                    f"local de la ciudad."),
        "tabla": filas,
    }


def _vacantes_catastro(catastro: dict, anuncios: Counter, abiertos: Counter, flujos: dict) -> dict:
    """Cuántos locales hay dados de alta en el Catastro y cuántos negocios abiertos hay en el mapa.

    La diferencia no es la vacancia: el uso catastral se queda viejo (un local pasa a almacén, garaje o
    vivienda y nadie lo actualiza) y ni OpenStreetMap ni Overture mapean todos los negocios. Por eso la
    tabla se llama «sin negocio abierto» y el resumen dice que es un techo, no un recuento de vacíos."""
    filas = []
    for c in catastro["calles"]:
        hay = abiertos.get(c["calle"], 0)
        if c["locales"] >= 5:
            filas.append({"calle": c["calle"], "locales": c["locales"], "m2": c.get("m2"),
                          "anuncios": anuncios.get(c["calle"], 0), "locales_abiertos": hay,
                          "sin_negocio": max(0, c["locales"] - hay),
                          "sin_negocio_pct": round(max(0.0, 1 - hay / c["locales"]) * 100, 1),
                          "peatones": round(flujos.get(c["calle"], 0))})
    filas.sort(key=lambda f: -f["locales"])
    total = sum(f["locales"] for f in filas)
    abiertos_tot = sum(min(f["locales"], f["locales_abiertos"]) for f in filas)
    m2 = sum(c.get("m2_total") or 0 for c in catastro["calles"])
    return {"id": "vacantes", "titulo": "Locales dados de alta y negocios abiertos, calle a calle",
            "resumen": (f"El Catastro da {miles(total)} locales a pie de calle en estas {len(filas)} calles, "
                        f"unos {miles(round(m2 / 1000))} mil m² de local. En el mapa hay {miles(abiertos_tot)} negocios "
                        f"abiertos en esas mismas calles. La diferencia no es toda vacancia: el uso del Catastro se "
                        f"queda viejo cuando un local pasa a almacén, garaje o vivienda, y ni OpenStreetMap ni Overture "
                        f"mapean todos los negocios. Léela como el techo de locales libres, no como los que están vacíos."),
            "tabla": filas[:40]}


def analisis_vacantes(city: City) -> dict:
    """Locales anunciados en alquiler frente a locales abiertos, calle a calle."""
    import json as _json
    try:
        with open("docs/alquiler.js", encoding="utf-8") as fh:
            crudo = fh.read()
        anuncios = _json.loads(crudo.split("window.ALQUILER=", 1)[1].rstrip(";\n"))
    except (OSError, ValueError, IndexError):
        return {"id": "vacantes", "titulo": "Locales vacíos", "resumen": "Sin anuncios.", "tabla": []}
    anuncios = Counter(l["calle_modelo"] for l in anuncios["locales"] if l.get("calle_modelo"))
    abiertos = Counter(b.street for b in city.businesses if b.street)
    flujos = {r["name"]: r["footfall"] for r in city.street_table()}
    if datos.CATASTRO:
        return _vacantes_catastro(datos.CATASTRO, anuncios, Counter(b.street for b in city.businesses if b.street and b.sector),
                                  flujos)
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


_G = datos.INE["gasto"]["grupos_clm"]
_T = datos.INE["gasto"]["por_tipo"]
_CLM = datos.INE["gasto"]["clm_sobre_es"]

#: Gasto anual por persona en Castilla-La Mancha (INE, EPF 2025) en lo que vende cada categoría.
#: Los grupos vienen de la región; las partidas finas, de España por el nivel de gasto de la región.
GASTO_PERSONA = {
    "alimentacion": _G["Productos alimenticios"] + _G["Bebidas no alcohólicas"] + _G["Bebidas alcohólicas"]
    + _G["Tabaco"],
    "hosteleria": _G["Restauración"],
    "tiendas": _G["Artículos de vestir"] + _G["Calzado"] + _G["Efectos personales no declarados anteriormente"]
    + _G["Muebles, artículos de amueblamiento, alfombras y otros revestimientos para suelos"]
    + _G["Electrodomésticos"] + _G["Cristalería, vajilla, cubertería y otros utensilios del hogar"]
    + _G["Herramientas para casa y jardín"] + _G["Artículos textiles para el hogar"]
    + _G["Equipos de información y de comunicaciones y software"] + _G["Libros, prensa y papelería"]
    + _G["Juegos, juguetes y pasatiempos"] + _T["floristeria"]["eur_persona"] * _CLM
    + _G["Cuidados personales"] - _T["peluqueria"]["eur_persona"] * _CLM,
    "servicios_personales": _T["peluqueria"]["eur_persona"] * _CLM,
    "salud": _G["Medicamentos y productos sanitarios"] + _T["dental"]["eur_persona"] * _CLM
    + _T["mascotas"]["eur_persona"] * _CLM,
    "automocion": _G["Compra de vehículos"] + _G["Utilización de vehículos personales"],
}

#: Las tres categorías que se comparan juntas con el gasto en alimentos de los hogares.
ALIMENTACION = ("supermercado", "panaderia", "alimentacion_otros")
GRUPOS = {"alimentacion": ("Alimentación, bebidas y tabaco", ALIMENTACION),
          "tiendas": ("Ropa, hogar y otras tiendas", ("moda", "hogar", "otros_comercio"))}


def gasto_por_persona(categoria: str) -> float:
    """Euros de noviembre de 2026 al año, con IVA."""
    return GASTO_PERSONA.get(categoria, 0.0) * datos.IPC_2025


#: Reparto modal del Plan de Movilidad Urbana Sostenible de Talavera (PMUS, 2024).
#: Los viajes al trabajo son de INE, Indicadores Urbanos: el plan usaba los de 2011 (10,23% a pie);
#: aquí van los de 2021.
PMUS = {
    "a_pie_global": 30.91,
    "a_pie_internos": 47.33,
    "bici": 0.44,
    "transporte_publico_internos": 1.83,
    "trabajo_a_pie": datos.INE["urbanos"]["trabajo_a_pie_pct"]["valor"],
    "trabajo_coche": datos.INE["urbanos"]["trabajo_coche_pct"]["valor"],
    "trabajo_bus": datos.INE["urbanos"]["trabajo_bus_pct"]["valor"],
}


def analisis_pmus(city: City) -> dict:
    """Contrasta el modelo con el reparto modal del plan de movilidad de la ciudad."""
    peatones = sum(z.residents for z in city.zones.values())
    viajes_pie = peatones * sum(eco.TRIP_RATES.values())
    # viajes internos por persona y día: el PMUS no da el total, se usa 3,4 (media española)
    viajes_internos = peatones * 3.4
    cuota = viajes_pie / viajes_internos * 100
    trabajo_pie = (eco.TRIP_RATES["trabajo"] / 2 / 0.85) / eco.ASSUMPTIONS["employment_rate"] * 100
    filas = [
        {"control": "Cuota de viajes a pie sobre viajes internos",
         "modelo": round(cuota, 1), "pmus": PMUS["a_pie_internos"], "fuente": "PMUS Talavera 2024"},
        {"control": "Cuota de viajes a pie sobre el total (incluye salidas del municipio)",
         "modelo": None, "pmus": PMUS["a_pie_global"], "fuente": "PMUS Talavera 2024"},
        {"control": "Desplazamientos al trabajo a pie",
         "modelo": round(trabajo_pie, 1), "pmus": PMUS["trabajo_a_pie"],
         "fuente": "INE, Indicadores Urbanos 2021"},
        {"control": "Cuota de la bicicleta", "modelo": 0.0, "pmus": PMUS["bici"],
         "fuente": "PMUS Talavera 2024"},
    ]
    return {
        "id": "pmus", "titulo": "Contraste con el plan de movilidad de la ciudad",
        "resumen": (f"El modelo mueve a pie {miles(round(viajes_pie))} viajes al día, el {round(cuota)}% de los "
                    f"viajes internos estimados; el PMUS de Talavera da un {_coma(PMUS['a_pie_internos'], 0)}% para "
                    f"los viajes internos. La cuota global del plan es menor ({_coma(PMUS['a_pie_global'], 0)}%) "
                    f"porque incluye salidas del municipio en coche. En los desplazamientos al trabajo "
                    f"a pie, el modelo da un {round(trabajo_pie)}% y el INE un {round(PMUS['trabajo_a_pie'])}%."),
        "ejemplo": (f"Ejemplo: de los {miles(peatones * eco.ASSUMPTIONS['employment_rate'])} vecinos con trabajo, "
                    f"{miles(peatones * eco.ASSUMPTIONS['employment_rate'] * PMUS['trabajo_a_pie'] / 100)} van andando. "
                    f"Son {miles(peatones * eco.TRIP_RATES['trabajo'])} viajes un día laborable, contando la vuelta y que "
                    f"el 15% no va ese día."),
        "tabla": filas, "fuente": "PMUS Talavera de la Reina (2024)",
    }


def analisis_fuga(city: City) -> dict:
    """Lo que gastan los vecinos frente a lo que venden los locales que tocan a la ciudad."""
    zonas = [z for z in city.zones.values() if z.residents > 5]
    habitantes = sum(z.residents for z in zonas)
    renta = datos.RENTA["talavera"]
    ventas_zona = defaultdict(float)
    dibujado, tocan = defaultdict(float), defaultdict(float)
    categoria = {}
    for b in city.businesses:
        if b.sector:
            v = ventas(city)[b.id]
            ventas_zona[zone_key(b.x, b.y)] += v
            dibujado[b.category] += v
            categoria.setdefault(b.sector, Counter())[b.category] += 1
    hay = Counter(b.sector for b in city.businesses if b.sector)
    for sector, cats in categoria.items():
        # los locales que faltan en el mapa van a la categoría más común de su sector
        tocan[cats.most_common(1)[0][0]] += sectores.VENTAS[sector] * sectores.mercado(sector, hay[sector])
    total_persona = sum(gasto_por_persona(c) for c in GASTO_PERSONA)
    filas = []
    for z in zonas:
        pot = z.residents * total_persona * z.renta / renta
        vende = ventas_zona.get(z.key, 0.0)
        filas.append({"zona": _sector(z.x, z.y), "residentes": round(z.residents), "renta": round(z.renta),
                      "gasto_potencial": round(pot), "facturacion_local": round(vende),
                      "cobertura_pct": round(vende / pot * 100, 1), "fuga": round(max(0.0, pot - vende))})
    filas.sort(key=lambda f: -f["fuga"])
    cats = []
    for clave in GASTO_PERSONA:
        nombre, grupo = GRUPOS.get(clave, (eco.CATEGORY_LABEL.get(clave, clave), (clave,)))
        pot = habitantes * gasto_por_persona(clave)
        venden, reales = sum(dibujado[c] for c in grupo), sum(tocan[c] for c in grupo)
        cats.append({"categoria": nombre, "clave": clave,
                     "gasto_persona": round(gasto_por_persona(clave)), "gasto_vecinos": round(pot),
                     "facturacion": round(venden), "sector_completo": round(reales),
                     "cobertura_pct": round(reales / pot * 100)})
    cats.sort(key=lambda c: -c["gasto_vecinos"])
    pot_com, reales = sum(c["gasto_vecinos"] for c in cats), sum(c["sector_completo"] for c in cats)
    hos = next(c for c in cats if c["clave"] == "hosteleria")
    return {
        "id": "fuga", "titulo": "Lo que gastan los vecinos y lo que venden las tiendas",
        "resumen": (f"Los vecinos de la ciudad gastan {round(pot_com / 1e6)} M€ al año en lo que venden estos locales, con "
                    f"IVA. Los que le tocan a Talavera venden {round(reales / 1e6)} M€ sin IVA, el "
                    f"{round(reales / pot_com * 100)}%. Ahí caben también los pueblos, los turistas y las empresas."),
        "ejemplo": (f"Ejemplo: en bares y restaurantes cada persona gasta {miles(hos['gasto_persona'])} € al año. Por "
                    f"{miles(habitantes)} vecinos son {round(hos['gasto_vecinos'] / 1e6)} M€, y los locales de hostelería "
                    f"que tocan a la ciudad venden {round(hos['sector_completo'] / 1e6)} M€."),
        "potencial_comercial": pot_com, "facturacion_comercial": round(sum(dibujado.values())),
        "sector_completo": reales, "cobertura_comercial_pct": round(reales / pot_com * 100),
        "tabla": filas[:25], "categorias": cats,
        "fuente": "INE, Encuesta de Presupuestos Familiares 2025 y Estadística Estructural de Empresas 2024",
    }


def cierre_anual(supervivencia: list[float]) -> float:
    """De cada empresa que empieza un año, qué parte cierra antes del siguiente (media de cinco años)."""
    return 1 - supervivencia[4] ** (1 / 5)


def analisis_riesgo(ranking_dentro: list[dict]) -> dict:
    """La probabilidad de perder dinero del modelo frente a las empresas que cierran de verdad."""
    por_tipo = defaultdict(list)
    for r in ranking_dentro:
        por_tipo[r["id"]].append(r["prob_perdida"])
    filas = []
    for t in cat_mod.CATALOG:
        if t["id"] not in por_tipo or t["id"] == "coworking" or not t["real"]["supervivencia"]:
            continue
        s5 = t["real"]["supervivencia"]
        filas.append({"tipo": t["nombre"], "id": t["id"], "perdida_pct": round(statistics.median(por_tipo[t["id"]]) * 100),
                      "cierre_pct": round(cierre_anual(s5) * 100, 1), "a_1_ano": round(s5[0] * 100),
                      "a_3_anos": round(s5[2] * 100), "a_5_anos": round(s5[4] * 100)})
    filas.sort(key=lambda f: f["a_5_anos"])
    caf = next(f for f in filas if f["id"] == "cafeteria")
    return {"id": "riesgo", "titulo": "Cuántos aguantan de verdad",
            "resumen": ("El INE sigue a las empresas que nacieron en 2019. A su lado va la probabilidad de perder dinero que "
                        "da el simulador en una calle media, que no se calculó con ese dato. En hostelería se parecen; en "
                        "casi todas las tiendas el simulador da menos riesgo que los cierres reales, así que ahí conviene "
                        "fiarse más del INE. Cerrar y perder dinero no son lo mismo."),
            "ejemplo": (f"Ejemplo: de cada 100 bares y restaurantes abiertos en 2019, a los cinco años quedaban "
                        f"{caf['a_5_anos']}: cierra el {_coma(caf['cierre_pct'])}% cada año. A una cafetería con el dueño "
                        f"dentro el simulador le da un {caf['perdida_pct']}% de probabilidad de perder dinero en un año."),
            "tabla": filas}


def analisis_cuentas() -> dict:
    """La cuenta del simulador en un sitio normal frente a la de las microempresas del INE."""
    from . import negocio as neg

    filas = []
    for t in cat_mod.CATALOG:
        if t["id"] == "custom" or t.get("b2b", {}).get("puestos"):
            continue
        r = t["real"]
        ventas = r["ventas_jornada"] * t["personal"] / 12
        c = neg.cuenta(t, ventas, 1000, dentro=True)
        alquiler = t["m2"] * neg.alquiler_m2(t["m2"], 1000)
        s = datos.INE["sectores"][t["id"]]
        filas.append({"tipo": t["nombre"], "id": t["id"], "queda_modelo": round(c["p50"] / ventas * 100),
                      "queda_ine": round(r["excedente_pct"] * 100), "alquiler_modelo": round(alquiler / ventas * 100),
                      "alquiler_ine": round(s["exteriores_pct"] * s["alquiler_pct_exteriores"] * 100)})
    caf = next(f for f in filas if f["id"] == "cafeteria")
    cerca = sum(abs(f["queda_modelo"] - f["queda_ine"]) <= 8 for f in filas)
    return {"id": "cuentas", "titulo": "La cuenta del simulador contra la del INE",
            "resumen": (f"Lo que queda de cada 100 € vendidos en un sitio normal, con el dueño dentro, y lo que les queda a "
                        f"las empresas de 2 a 9 personas según el INE. En {cerca} de {len(filas)} negocios la diferencia es "
                        f"de 8 € o menos. El alquiler sale de anuncios de Talavera, y el del INE, de lo que pagan de verdad."),
            "ejemplo": (f"Ejemplo: en una cafetería, el simulador deja {caf['queda_modelo']} € de cada 100 y el INE, "
                        f"{caf['queda_ine']} €. El alquiler se lleva {caf['alquiler_modelo']} € en el simulador y "
                        f"{caf['alquiler_ine']} € en el INE."),
            "tabla": filas}


def analisis_mercado(mercado) -> dict:
    """Por tipo: cuánto vende uno medio, cuántos hay y qué parte de la demanda es de fuera."""
    filas = []
    for t in cat_mod.CATALOG:
        r = t["real"]
        # estos usan la ficha de otra actividad: en una tabla de medias confundirían
        if t["id"] in ("custom", "coworking", "heladeria", "copas"):
            continue
        m = mercado.tipos.get(t["id"])
        gasto = r["gasto_persona"] * eco.POP_CITY_2025 if r["gasto_persona"] else None
        filas.append({"tipo": t["nombre"], "id": t["id"], "actividad": r["actividad"], "ventas_local": r["ventas_local"],
                      "ocupados": r["ocupados_local"], "locales": r["locales_talavera"], "gasto_persona": r["gasto_persona"],
                      "gasto_ciudad": round(gasto) if gasto else None,
                      "compras_pct": round(r["compras_pct"] * 100), "excedente_pct": round(r["excedente_pct"] * 100, 1),
                      "de_fuera_pct": round((1 - m["origen"]["vecinos"]) * 100) if m else None})
    filas.sort(key=lambda f: -f["ventas_local"])
    p = next(f for f in filas if f["id"] == "peluqueria")
    return {"id": "mercado", "titulo": "Lo que vende un negocio medio",
            "resumen": ("Ventas al año de un local medio en Castilla-La Mancha, sin IVA, y lo que gasta en ello cada "
                        "vecino. Es la vara de medir de todo el simulador: un negocio corriente en un sitio corriente vende "
                        "esto."),
            "ejemplo": (f"Ejemplo: cada vecino gasta {miles(p['gasto_persona'])} € al año en peluquería y estética, "
                        f"{_coma(p['gasto_ciudad'] / 1e6)} M€ en toda la ciudad. Le tocan unas {p['locales']} "
                        f"peluquerías y la media vende {miles(p['ventas_local'])} € sin IVA."),
            "tabla": filas}


def build_all(city: City) -> dict:
    """Ejecuta los análisis que no requieren reejecutar el modelo."""
    from .mercado import Mercado
    from .recomendador import recomendador

    mercado = Mercado(city)
    matriz = matriz_oportunidades(city, mercado=mercado)
    dentro = recomendador(city, dentro=True, mercado=mercado)
    return pon_ejemplos({
        "calles": analisis_calles(city),
        "horario": analisis_horario(city),
        "categorias": analisis_categorias(city),
        "censo": analisis_censo(city),
        "censo_locales": analisis_censo_locales(city),
        "mercado": analisis_mercado(mercado),
        "riesgo": analisis_riesgo(dentro),
        "cuentas": analisis_cuentas(),
        "saturacion": analisis_saturacion(city),
        "cobertura": analisis_cobertura(city),
        "empleo": analisis_empleo(city),
        "turismo": analisis_turismo(city),
        "empresas": analisis_empresas(),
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
        "validacion": analisis_validacion(city, dentro),
    })


def pon_ejemplos(d: dict) -> dict:
    """Un caso concreto para cada análisis que no traiga el suyo, sacado de su propia tabla."""
    f = lambda k, i=0: d[k]["tabla"][i]  # noqa: E731
    c, cat, sat, cob = f("calles"), f("categorias"), f("saturacion"), f("cobertura")
    par, anc = f("canibalizacion"), f("anclas")
    agl = next((x for x in d["aglomeracion"]["tabla"] if x["categoria"] == eco.CATEGORY_LABEL["hosteleria"]), f("aglomeracion"))
    div, cap = f("diversidad"), f("capacidad")
    vac = max(d["vacantes"]["tabla"], key=lambda x: x["anuncios"])
    h, emp = d["horario"], d["empleo"]
    cola = d["calles"]["cola"][-1]
    hora = max(d["horarios"]["tabla"], key=lambda x: x["locales_abiertos"])
    textos = {
        "calles": f"Ejemplo: por {c['calle']} pasan {miles(c['peatones'])} personas un día laborable, {miles(c['pico'])} en "
                  f"la hora punta; por {cola['calle']}, {miles(cola['peatones'])}.",
        "horario": f"Ejemplo: a las {h['pico_hora']}:00 hay {miles(h['pico_valor'])} pases y a las 23:00, "
                   f"{miles(h['serie'][23])}. Un pase es una persona cruzando un tramo: quien recorre diez tramos cuenta diez.",
        "categorias": f"Ejemplo: {cat['locales']} locales de «{cat['categoria'].lower()}» venden {round(cat['facturacion'] / 1e6)} M€ "
                      f"al año, {miles(cat['facturacion_local'])} € cada uno.",
        "saturacion": f"Ejemplo: {sat['locales']} locales de «{sat['categoria'].lower()}» entre {miles(eco.POP_CITY_2025)} "
                      f"vecinos son {_coma(sat['por_1000'], 1)} por cada 1.000.",
        "cobertura": f"Ejemplo: el {_coma(cob['5 min'])}% de los vecinos tiene un supermercado o tienda de comida a cinco "
                     f"minutos andando, unos 400 m de calle.",
        "empleo": f"Ejemplo: de cada 100 vecinos trabajan {round(eco.OCUPADOS * 100)} (paro del "
                  f"{_coma(datos.INE['urbanos']['paro_pct']['valor'])}% según el INE), y los locales del mapa dan empleo a "
                  f"{round(emp['empleo_local'] / eco.POP_CITY_2025 * 100)}.",
        "canibalizacion": f"Ejemplo: {par['a']} y {par['b']} están a {par['metros']} m y se reparten "
                          f"{miles(par['visitas_juntas'])} visitas al día.",
        "anclas": f"Ejemplo: a {anc['local']} van {miles(anc['visitas'])} personas andando al día y cada una cruza unos "
                  f"{round(anc['tramos'])} tramos de calle. Tiene {anc['locales_cerca']} locales a menos de 150 m.",
        "aglomeracion": f"Ejemplo: en «{agl['categoria'].lower()}», un local con pocos vecinos de lo suyo recibe "
                        f"{miles(agl['visitas_solo'])} visitas al día y uno rodeado, {miles(agl['visitas_agrupado'])}.",
        "diversidad": f"Ejemplo: {div['calle']} tiene {div['locales']} locales de {div['categorias']} categorías y "
                      f"{miles(div['peatones'])} peatones al día.",
        "capacidad": f"Ejemplo: {cap['local']} recibe unos {miles(cap['visitas'])} clientes y en {miles(cap['m2_estimados'])} "
                     f"m² caben {miles(cap['capacidad'])} al día: está al {round(cap['ocupacion'] * 100)}%.",
        "horarios": f"Ejemplo: a las {hora['hora']}:00 hay {miles(hora['locales_abiertos'])} locales abiertos y "
                    f"{miles(hora['peatones'])} pases, {miles(hora['peatones_por_local'])} por local.",
        "vacantes": f"Ejemplo: en {vac['calle']} hay {vac['anuncios']} locales en alquiler y {vac['locales_abiertos']} abiertos "
                    f"en el mapa.",
        "validacion": "Ejemplo: el riesgo de una cafetería se calcula con sus costes y sus ventas. Los cierres del INE no "
                      "entran en esa cuenta, así que si se parecen es buena señal.",
    }
    for k, t in textos.items():
        d[k].setdefault("ejemplo", t)
    return d


def analisis_contraste(categorias: list, viables: dict, pop: int, probadas: int = 140) -> dict:
    """Contrasta lo que el modelo cree viable con los negocios que de verdad existen.

    categorias: filas de analisis_categorias (locales dibujados por categoría de OSM).
    viables: calles donde el negocio, con el dueño dentro, gana dinero en un año normal, por tipo.
    Se compara por categoría y no por tipo porque OSM no distingue, por ejemplo, una
    tienda gourmet de un colmado: varios tipos del catálogo comparten categoría.
    """
    tipos_por_cat: dict[str, list] = {}
    for t in cat_mod.CATALOG:
        if t["id"] != "custom":
            for c in t["cats"]:
                tipos_por_cat.setdefault(c, []).append(t)
    filas = []
    for row in categorias:
        tipos = tipos_por_cat.get(row["clave"], [])
        vivs = [viables[t["id"]] for t in tipos if t["id"] in viables]
        mejor = max(vivs) if vivs else None
        if not tipos:
            veredicto = "el catálogo no prueba este tipo"
        elif not mejor:
            veredicto = "el modelo no ve viable ningún tipo de esta categoría"
        else:
            veredicto = "coinciden"
        filas.append({
            "categoria": row["categoria"], "clave": row["clave"], "reales": row["locales"],
            "por_10k": round(row["locales"] / pop * 10000.0, 1) if pop else 0.0,
            "tipos": [t["nombre"] for t in tipos], "viables_mejor": mejor, "probadas": probadas,
            "veredicto": veredicto,
        })
    filas.sort(key=lambda f: -f["reales"])
    total = sum(f["reales"] for f in filas)
    no_expl = sum(f["reales"] for f in filas if f["veredicto"].startswith("el modelo no ve viable"))
    pct = round(100.0 * no_expl / total) if total else 0
    return {
        "id": "contraste",
        "titulo": "Lo que el modelo dice y lo que la ciudad ya tiene",
        "resumen": (f"De {miles(total)} locales reales, {no_expl} ({pct}%) están en categorías donde el modelo no ve "
                    "ningún negocio que gane dinero en un año normal con el dueño dentro." if no_expl else
                    f"La ciudad tiene {miles(total)} locales en el mapa. En todas las categorías que se prueban hay calles donde "
                    "un negocio gana dinero en un año normal con el dueño dentro: el modelo no niega lo que ya existe."),
        "no_explicados": no_expl, "total_reales": total, "pct_no_explicados": pct,
        "filas": filas,
    }
