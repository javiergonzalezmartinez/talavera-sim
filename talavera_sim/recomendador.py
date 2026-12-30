"""Captación de cada calle y recomendador negocio × calle."""
from __future__ import annotations

import math

from . import catalog as cat_mod
from . import economics as eco
from . import negocio as neg
from .mercado import Mercado
from .model import City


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


def recomendador(city: City, max_calles: int = 140, dentro: bool = False,
                 mercado: Mercado | None = None) -> list[dict]:
    """Combinaciones negocio × calle ordenadas por lo que queda en un año malo (P10).

    dentro=True es el negocio de toda la vida: el dueño ocupa uno de los puestos y no se paga
    nómina. Lo que queda es su sueldo.
    """
    calles = captaciones(city)[:max_calles]
    mercado = mercado or Mercado(city)
    oficinas = [b for b in city.businesses if b.category == "oficinas"]
    salida = []
    for t in cat_mod.CATALOG:
        if t["id"] == "custom":
            continue
        for c in calles:
            fila = {"tipo": t["nombre"], "id": t["id"], "calle": c["calle"], "tipo_calle": c["tipo"],
                    "pob_10": c["pob_10"], "peatones": c["peatones"]}
            if t["canal"] == "b2b":
                # la calle no trae clientes a una consultoría: solo cambia el alquiler
                cerca = sum(1 for b in oficinas if math.hypot(b.x - c["x"], b.y - c["y"]) < 1000)
                ventas = neg.ventas_b2b(t)
                fila.update({"clientes": None, "sitio": 1.0, "b2b": True, "oficinas_1km": cerca})
            else:
                ventas = mercado.ventas(t, c["x"], c["y"], c["peatones"]) / 12.0
                normales = t["real"]["ventas_jornada"] * t["personal"] / 12.0
                fila.update({"clientes": round(neg.clientes_dia(t, ventas), 1), "sitio": round(ventas / normales, 2)})
                ventas += neg.ventas_eventos(t)
            fila.update(neg.cuenta(t, ventas, c["peatones"], dentro))
            salida.append(fila)
    salida.sort(key=lambda r: -r["p10"])
    return salida


def mejores_por_tipo(ranking: list[dict], n: int = 3) -> list[dict]:
    """Las n mejores calles de cada negocio. Sin esto, un solo tipo ocuparía todo el ranking."""
    cuenta: dict[str, int] = {}
    out = []
    for r in ranking:
        cuenta[r["id"]] = cuenta.get(r["id"], 0) + 1
        if cuenta[r["id"]] <= n:
            out.append(r)
    return out
