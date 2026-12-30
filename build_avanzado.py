"""Análisis avanzados: captación de cada calle y recomendador negocio × calle.

Genera docs/avanzado.js con:
· captación: población a 5, 10 y 15 minutos andando desde cada calle
· recomendador: las mejores combinaciones negocio-calle ordenadas por el
  beneficio pesimista (P10), no por el optimista
"""
from __future__ import annotations

import json
import math
import statistics

from talavera_sim import analytics as an
from talavera_sim import catalog as cat_mod
from talavera_sim import economics as eco
from talavera_sim.model import City, zone_key

RAW = "raw/osm_urban.json"
SALIDA = "docs/avanzado.js"


def captaciones(city: City) -> list[dict]:
    zonas = [z for z in city.zones.values() if z.residents > 1]
    calles: dict[str, dict] = {}
    for s in city.segments:
        if not s["name"]:
            continue
        c = calles.setdefault(s["name"], {"x": 0.0, "y": 0.0, "n": 0})
        c["x"] += (s["a"][0] + s["b"][0]) / 2
        c["y"] += (s["a"][1] + s["b"][1]) / 2
        c["n"] += 1
    flujos = {r["name"]: r for r in city.street_table()}
    filas = []
    for nombre, c in calles.items():
        c["x"] /= c["n"]
        c["y"] /= c["n"]
        pob = {400: 0.0, 800: 0.0, 1200: 0.0}
        for z in zonas:
            d = math.hypot(z.x - c["x"], z.y - c["y"]) * eco.ASSUMPTIONS["detour_factor"]
            for radio in pob:
                if d <= radio:
                    pob[radio] += z.residents
        info = flujos.get(nombre, {})
        filas.append({
            "calle": nombre, "x": round(c["x"], 1), "y": round(c["y"], 1),
            "pob_5": round(pob[400]), "pob_10": round(pob[800]), "pob_15": round(pob[1200]),
            "peatones": round(info.get("footfall", 0)),
            "tipo": info.get("class", "barrio"),
            "locales": info.get("businesses", 0),
        })
    filas.sort(key=lambda f: -f["pob_10"])
    return filas


def factores_calibracion(city: City) -> dict[str, float]:
    """Corrige la generosidad del modelo por categoría con el gasto real de los hogares.

    Si el comercio simulado de una categoría factura más que la capacidad de gasto de
    los vecinos (EPF del INE), se descuenta ese exceso. Nunca se infla al alza.
    """
    fuga = an.analisis_fuga(city)
    factores = {}
    for fila in fuga["categorias"]:
        cob = fila["cobertura_pct"]
        if cob and cob > 100:
            factores[fila["clave"]] = round(100.0 / cob, 3)
        else:
            factores[fila["clave"]] = 1.0
    return factores


def recomendador(city: City, max_calles: int = 140, familiar: bool = False) -> list[dict]:
    """Combinaciones negocio × calle ordenadas por el beneficio pesimista (P10).

    familiar=True modela el local de toda la vida: el dueño trabaja dentro (no cobra
    nómina) y el alquiler es el del cuarto más barato de los anuncios reales, no el
    de la calle. Es la forma en la que de verdad aguantan media ciudad.
    """
    calles = captaciones(city)[:max_calles]
    factores = factores_calibracion(city)
    zonas = [z for z in city.zones.values() if z.residents > 1]
    denom = {}
    for purpose in ("compra_diaria", "compra_ocio", "hosteleria", "servicios", "salud", "paseo"):
        beta = eco.BETA[purpose]
        pesos = eco.PURPOSE_CATEGORIES[purpose]
        dests = [(b, pesos.get(b.category, 0.0) * max(b.employees, 1.0))
                 for b in city.businesses if pesos.get(b.category, 0.0) > 0]
        denom[purpose] = [
            sum(w * math.exp(-math.hypot(b.x - z.x, b.y - z.y)
                             * eco.ASSUMPTIONS["detour_factor"] / beta) for b, w in dests)
            for z in zonas
        ]
    universo = sum(1 for b in city.businesses if b.category in ("oficinas", "otros_comercio", "servicios_personales",
                                                                "hosteleria", "salud", "moda", "ocio_cultura"))
    oficinas = [b for b in city.businesses if b.category == "oficinas"]
    salida = []
    for t in cat_mod.CATALOG:
        if t["id"] == "custom":
            continue
        if t["canal"] == "b2b":
            for c in calles:
                # la calle no trae clientes a una consultoría: cambia imagen, acceso y precio
                factor_ubi = {"centro": 1.10, "eje": 1.00, "barrio": 0.95, "periferia": 0.85}.get(c["tipo"], 0.95)
                cerca = sum(1 for b in oficinas if math.hypot(b.x - c["x"], b.y - c["y"]) < 1000)
                factor_comp = 1.0 / (1.0 + 0.004 * max(0, cerca - 1))
                cli = universo * t["b2b"]["clientes_por_ano"] * factor_ubi * factor_comp
                if t["b2b"].get("puestos"):
                    ingresos = t["b2b"]["puestos"] * t["b2b"].get("ocupacion", 0.6) * t["b2b"]["cuota_mes"] * factor_ubi
                else:
                    # ancla real: cifra de negocios por persona ocupada en «Actividades profesionales,
                    # científicas y técnicas» (INE, Estadística Estructural de Empresas 2024): 115.880 €
                    ingresos = t["personal"] * eco.INGRESOS_POR_OCUPADO_PROF * factor_ubi * factor_comp / 12.0
                rent_clase = eco.RENT.get(c["tipo"], eco.RENT["barrio"])
                rent = t["m2"] * (min(rent_clase, eco.RENT_FAMILIAR) if familiar else rent_clase)
                gente = max(t["personal"], math.ceil(ingresos / cat_mod.COSTS["ingresos_por_persona"]))
                staff = max(0, gente - 1) * cat_mod.COSTS["personal_mes"] if familiar else gente * cat_mod.COSTS["personal_mes"]
                otros = t["m2"] * cat_mod.COSTS["otros_m2_mes"] + cat_mod.COSTS["otros_fijo_mes"]
                variable = ingresos * cat_mod.COSTS["variables_pct"]
                p50 = ingresos * cat_mod.MARGEN.get(t["id"], 0.45) - (rent + staff + otros + variable)
                sigma = abs(ingresos * cat_mod.MARGEN.get(t["id"], 0.45)) * 0.30
                salida.append({
                    "tipo": t["nombre"], "id": t["id"], "calle": c["calle"], "tipo_calle": c["tipo"],
                    "visitas": round(cli / 12, 1), "ingresos": round(ingresos),
                    "p50": round(p50), "p10": round(p50 - 1.28 * sigma), "p90": round(p50 + 1.28 * sigma),
                    "prob_perdida": round(max(0.0, min(1.0, 0.5 - p50 / (2.563 * max(sigma, 1)))), 2),
                    "inversion": round(t["m2"] * 350 + rent * 3),
                    "pob_10": c["pob_10"], "peatones": c["peatones"], "calibracion": round(factor_ubi * factor_comp, 2),
                    "b2b": True, "oficinas_1km": cerca,
                })
            continue
        cw = {}
        for purpose, pesos in eco.PURPOSE_CATEGORIES.items():
            w = sum(pesos.get(c, 0.0) for c in t["cats"])
            if w > 0:
                cw[purpose] = w
        for c in calles:
            huff = 0.0
            for purpose, w in cw.items():
                beta = eco.BETA[purpose]
                a = t["atraccion"] * w
                for i, z in enumerate(zonas):
                    d = math.hypot(z.x - c["x"], z.y - c["y"]) * eco.ASSUMPTIONS["detour_factor"]
                    u = a * math.exp(-d / beta)
                    huff += z.residents * eco.TRIP_RATES[purpose] * u / (denom[purpose][i] + u)
            vis = 0.8 + 0.2 * min(1.0, c["peatones"] / 6000.0)
            visitas = (c["peatones"] * t["captura"] if t["canal"] == "flujo"
                       else huff * vis + c["peatones"] * t["captura"] * 0.35 if t["canal"] == "mixto"
                       else huff * vis)
            factor = (sum(factores.get(c, 1.0) for c in t["cats"]) / len(t["cats"]))
            ingresos = visitas * t["conversion"] * t["ticket"] * cat_mod.COSTS["dias_mes"] * factor
            if t.get("eventos"):
                ingresos += t["eventos"]["por_mes"] * t["eventos"]["personas"] * t["eventos"]["ticket"]
            margen = cat_mod.MARGEN.get(t["id"], 0.45)
            bruto = ingresos * margen
            if familiar:
                rent = t["m2"] * min(eco.RENT.get(c["tipo"], eco.RENT["barrio"]), eco.RENT_FAMILIAR)
                gente = max(t["personal"], math.ceil(ingresos / cat_mod.COSTS["ingresos_por_persona"]))
                staff = max(0, gente - 1) * cat_mod.COSTS["personal_mes"]
            else:
                rent = t["m2"] * eco.RENT.get(c["tipo"], eco.RENT["barrio"])
                staff = max(t["personal"], math.ceil(ingresos / cat_mod.COSTS["ingresos_por_persona"])) * cat_mod.COSTS["personal_mes"]
            otros = t["m2"] * cat_mod.COSTS["otros_m2_mes"] + cat_mod.COSTS["otros_fijo_mes"]
            variable = ingresos * cat_mod.COSTS["variables_pct"]
            costes = rent + staff + otros + variable
            p50 = bruto - costes
            sigma = abs(bruto) * 0.30
            p10 = p50 - 1.28 * sigma
            p90 = p50 + 1.28 * sigma
            salida.append({
                "tipo": t["nombre"], "id": t["id"], "calle": c["calle"], "tipo_calle": c["tipo"],
                "visitas": round(visitas), "ingresos": round(ingresos),
                "p50": round(p50), "p10": round(p10), "p90": round(p90),
                "prob_perdida": round(max(0.0, min(1.0, 0.5 - p50 / (2.563 * max(sigma, 1)))), 2),
                "inversion": round(t["m2"] * 350 + rent * 3),   # obra + 3 meses de alquiler
                "pob_10": c["pob_10"], "peatones": c["peatones"],
                "calibracion": round(factor, 2),
            })
    salida.sort(key=lambda r: -r["p10"])
    return salida


def main() -> None:
    city = City(RAW)
    city.run()
    cap = captaciones(city)
    rec = recomendador(city)
    rec_fam = recomendador(city, familiar=True)
    por_tipo = {}
    for r in rec:
        por_tipo.setdefault(r["id"], r)
    viables = {}
    for r in rec:
        viables[r["id"]] = viables.get(r["id"], 0) + (1 if r["p10"] > 0 else 0)
    viables_fam = {}
    fam_tipo = {}
    for r in rec_fam:
        viables_fam[r["id"]] = viables_fam.get(r["id"], 0) + (1 if r["p10"] > 0 else 0)
        fam_tipo.setdefault(r["id"], r)
    contraste = an.analisis_contraste(
        an.analisis_categorias(city)["tabla"], viables, round(sum(z.residents for z in city.zones.values())))
    contraste_fam = an.analisis_contraste(
        an.analisis_categorias(city)["tabla"], viables_fam, round(sum(z.residents for z in city.zones.values())))
    tipos_viables = sum(1 for v in viables.values() if v > 0)
    tipos_viables_fam = sum(1 for v in viables_fam.values() if v > 0)
    datos = {
        "por_tipo": list(por_tipo.values()),
        "viables_por_tipo": viables,
        "viables_por_tipo_familiar": viables_fam,
        "familiar_por_tipo": list(fam_tipo.values()),
        "contraste": contraste,
        "contraste_familiar": contraste_fam,
        "resumen_familiar": {
            "viables_p10": sum(1 for r in rec_fam if r["p10"] > 0),
            "tipos_viables": tipos_viables_fam,
            "mejor_p10": rec_fam[0]["p10"] if rec_fam else None,
        },
        "tipos_viables": tipos_viables,
        "factores": factores_calibracion(city),
        "captacion": cap,
        "recomendador": rec[:60],
        "recomendador_familiar": rec_fam[:60],
        "resumen": {
            "calles": len(cap),
            "combinaciones": len(rec),
            "viables_p10": sum(1 for r in rec if r["p10"] > 0),
            "mejor_p10": rec[0]["p10"] if rec else None,
            "mediana_poblacion_10min": round(statistics.median(c["pob_10"] for c in cap)),
        },
        "fecha": "2026-12-30",
    }
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("window.AVANZADO=")
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(f"{len(cap)} calles, {len(rec)} combinaciones, "
          f"{datos['resumen']['viables_p10']} con P10 positivo")
    for r in rec[:8]:
        print(f"  {r['tipo'][:30]:32s} {r['calle'][:26]:28s} P10 {r['p10']:>7} €/mes  "
              f"P50 {r['p50']:>7}  prob. perder {r['prob_perdida']:.0%}  inversión {r['inversion']} €")


if __name__ == "__main__":
    main()
