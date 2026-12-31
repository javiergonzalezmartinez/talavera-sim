"""La cuenta de un negocio en una calle. Es la única: la usan el ranking y la matriz.

La app tiene la misma cuenta en ``docs/motor.js`` y los tests comprueban que las dos dan lo mismo.
Todo va sin IVA, en euros de noviembre de 2026, antes de impuestos y de descontar el desgaste de la obra.
"""
from __future__ import annotations

import math

from . import catalog as cat_mod
from . import datos
from . import economics as eco

SIGMA = cat_mod.COSTS["sigma"]
Z10 = 1.28            # percentil 10 de una normal


def prob_perdida(p50: float, sigma: float) -> float:
    """Probabilidad de acabar en pérdidas si el beneficio es normal (P10 = 0 da el 10%)."""
    if sigma <= 0:
        return 0.0 if p50 > 0 else 1.0
    return 0.5 * math.erfc(p50 / (sigma * math.sqrt(2)))


def alquiler_m2(m2: float, peatones: float) -> float:
    """Euros por m² y mes según los anuncios reales: baja con el tamaño y sube con el paso."""
    a = eco.ALQUILER
    e = a["base"] * (m2 / 120.0) ** a["metros"] * (max(peatones, 100.0) / 2000.0) ** a["paso"]
    return round(min(a["max"], max(a["min"], e)), 2)


def ventas_eventos(tipo: dict) -> float:
    ev = tipo.get("eventos")
    return ev["por_mes"] * ev["personas"] * ev["ticket"] / (1 + tipo["iva"]) if ev else 0.0


def clientes_dia(tipo: dict, ventas_mes: float, ticket: float | None = None) -> float:
    """Clientes por día abierto; en gimnasios y academias, socios o alumnos con cuota."""
    ticket = tipo["ticket"] if ticket is None else ticket
    dias = 1 if tipo.get("unidad") else tipo["dias"]
    return ventas_mes * (1 + tipo["iva"]) / ticket / dias


def ventas_b2b(tipo: dict, personas: float | None = None, tiron: float = 1.0) -> float:
    """Ventas al mes de un negocio que vive de empresas: la calle no las cambia, solo el alquiler."""
    b2b = tipo["b2b"]
    if b2b.get("puestos"):
        return b2b["puestos"] * min(1.0, b2b["ocupacion"] * tiron) * tipo["ticket"] / (1 + tipo["iva"])
    return tipo["real"]["ventas_jornada"] * (tipo["personal"] if personas is None else personas) * tiron / 12.0


def tope_ventas(tipo: dict, personas: float) -> float:
    """Lo más que atienden al mes esas personas: un 25% más que la media de su sector."""
    return tipo["real"]["ventas_jornada"] * cat_mod.COSTS["holgura"] / 12.0 * personas


def personas_necesarias(tipo: dict, ventas_mes: float, personas: float) -> float:
    """Jornadas completas para atender esas ventas, de media en media jornada."""
    return max(personas, math.ceil(ventas_mes / tope_ventas(tipo, 1) * 2 - 1e-9) / 2)


def cuenta(tipo: dict, ventas_mes: float, peatones: float, dentro: bool = False,
           m2: float | None = None, rent_m2: float | None = None) -> dict:
    """Cuenta de resultados de un mes medio, con su escenario malo y lo que cuesta abrir.

    Si vendrían más clientes de los que se pueden atender, se contrata o se dejan pasar: lo que
    deje más dinero.

    m2 y rent_m2 sirven para un local concreto que está en alquiler: se usan sus metros y el
    alquiler real del anuncio en vez de los del negocio tipo. Sin ellos, todo sigue igual.
    """
    gente = personas_necesarias(tipo, ventas_mes, tipo["personal"])
    mejor = _cuenta(tipo, ventas_mes, peatones, dentro, gente, m2, rent_m2)
    while gente > tipo["personal"]:
        gente -= 0.5
        otra = _cuenta(tipo, tope_ventas(tipo, gente), peatones, dentro, gente, m2, rent_m2)
        if otra["p50"] > mejor["p50"]:
            mejor = otra
    return mejor


def _cuenta(tipo: dict, ventas_mes: float, peatones: float, dentro: bool, gente: float,
            m2: float | None = None, rent_m2: float | None = None) -> dict:
    c, r = cat_mod.COSTS, tipo["real"]
    metros = tipo["m2"] if m2 is None else float(m2)
    alquiler = metros * (alquiler_m2(metros, peatones) if rent_m2 is None else float(rent_m2))
    nominas = max(0.0, gente - 1) if dentro else gente
    normales = r["ventas_jornada"] * tipo["personal"] / 12.0
    otros = r["otros_pct"] * (c["otros_fijos"] * normales + (1 - c["otros_fijos"]) * ventas_mes)
    bruto = ventas_mes * cat_mod.MARGEN[tipo["id"]]
    neto = bruto - alquiler - nominas * r["coste_jornada"] / 12.0 - otros
    p50 = neto - datos.cuota_autonomo(neto)
    sigma = abs(bruto) * SIGMA
    compras = ventas_mes - bruto
    return {
        "ingresos": round(ventas_mes), "p50": round(p50),
        "p10": round(p50 - Z10 * sigma), "p90": round(p50 + Z10 * sigma),
        "prob_perdida": round(prob_perdida(p50, sigma), 2), "personas": gente,
        "inversion": round(metros * tipo["obra_m2"] + tipo["equipo"] + compras * tipo["stock_meses"]
                           + alquiler * (c["meses_fianza"] + c["meses_adelantados"])),
    }
