"""Datos y supuestos de la ciudad: población, viajes a pie, horarios y tamaño de los locales.

Lo que tiene fuente se lee de ``datos.py``; lo que no, está en ``ASSUMPTIONS`` para poder revisarlo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import datos

# --------------------------------------------------------------------------
# Grounded inputs
# --------------------------------------------------------------------------

#: INE padrón, 1 Jan 2026 (table 2902): municipality of Talavera de la Reina.
POP_MUNICIPALITY_INE_2026 = datos.POB_MUNICIPIO
POP_MUNICIPALITY_INE_2025 = 83_803

#: citypopulation.de, locality "Talavera de la Reina" (capital del municipio), 2025 estimate.
POP_CITY_2025 = 79_246
POP_PEDANIAS = {
    "Talavera la Nueva": 1_285,
    "Gamonal": 936,
    "Barrio de Santa María": 709,
    "Colonia Nuestra Señora del Prado": 99,
    "El Casar de Talavera": 96,
}

CENTER = (39.9633, -4.8308)   # Plaza del Pan area
URBAN_RADIUS_M = 4000.0

# --------------------------------------------------------------------------
# Assumptions (labelled as such everywhere they surface)
# --------------------------------------------------------------------------

_URB = datos.INE["urbanos"]
#: Vecinos con trabajo: actividad y paro son del INE, sobre los mayores de 16 años (el 85%).
OCUPADOS = round(_URB["actividad_pct"]["valor"] / 100 * (1 - _URB["paro_pct"]["valor"] / 100) * 0.85, 3)

ASSUMPTIONS = {
    "employment_rate": OCUPADOS,      # share of residents with a job (INE)
    "student_rate": 0.15,             # share of residents in school/university on a weekday
    "detour_factor": 1.25,            # network distance / straight-line distance
    "levels_default": {"apartments": 4.0, "residential": 3.0, "terrace": 2.0,
                       "detached": 1.5, "house": 1.5, "yes": 2.5, "commercial": 3.0},
    # gente de fuera que anda por la calle un laborable, por vecino
    "visitor_share": round(datos.VISITANTES_DIA / POP_CITY_2025, 4),
    "weather_wet_factor": 0.72,       # footfall multiplier on a rainy day
    "sunday_factor": 0.45,            # footfall multiplier on Sunday vs a normal weekday
}

#: One-way pedestrian trip legs per resident per weekday, by purpose.
TRIP_RATES = {
    # El trabajo sale de datos: ocupados × 26% que va andando (INE, 2021) × ida y vuelta × 85% que va
    # ese día. El total cuadra con el 47% de viajes internos a pie del PMUS de Talavera; cómo se
    # reparte el resto entre motivos es un supuesto.
    "trabajo": round(OCUPADOS * _URB["trabajo_a_pie_pct"]["valor"] / 100 * 2 * 0.85, 2),
    "colegio": 0.15,
    "compra_diaria": 0.38,
    "compra_ocio": 0.19,
    "hosteleria": 0.25,
    "servicios": 0.17,
    "salud": 0.06,
    "paseo": 0.27,
}

#: Huff distance decay (metres) per purpose: e^{-d/beta}.
BETA = {
    "trabajo": 2500.0, "colegio": 1200.0, "compra_diaria": 450.0, "compra_ocio": 700.0,
    "hosteleria": 900.0, "servicios": 600.0, "salud": 1200.0, "paseo": 700.0,
}

#: Which business categories feed each purpose (and how strongly).
PURPOSE_CATEGORIES = {
    "compra_diaria": {"supermercado": 1.0, "panaderia": 0.6, "alimentacion_otros": 0.5},
    "compra_ocio": {"moda": 1.0, "hogar": 0.8, "otros_comercio": 0.5, "automocion": 0.3,
                    "ocio_cultura": 0.2},
    "hosteleria": {"hosteleria": 1.0},
    "servicios": {"servicios_personales": 1.0, "banca": 0.8, "administracion": 0.4,
                  "oficinas": 0.2},
    "salud": {"salud": 1.0},
    "paseo": {"ocio_cultura": 0.7, "hosteleria": 0.3, "moda": 0.2},
}

#: Share of daily trips by hour (0-23) for a weekday.
HOURLY = {
    "trabajo": [0.1, 0.0, 0.0, 0.0, 0.2, 0.9, 3.5, 10.0, 12.0, 6.0, 3.0, 3.0,
                3.5, 4.0, 3.5, 3.0, 3.5, 6.0, 9.0, 7.0, 3.5, 2.0, 1.0, 0.3],
    "colegio": [0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 3.0, 22.0, 20.0, 3.0, 1.5, 1.5,
                1.5, 2.0, 4.0, 6.0, 6.0, 4.0, 2.0, 1.0, 0.5, 0.3, 0.2, 0.0],
    "compra_diaria": [0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 2.0, 5.0, 8.0, 10.0, 11.0, 10.0,
                      9.0, 9.0, 7.0, 5.0, 5.0, 6.0, 6.0, 3.0, 1.5, 1.0, 0.5, 0.0],
    "compra_ocio": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 2.0, 3.0, 6.0, 9.0, 10.0,
                    9.0, 8.0, 7.0, 6.0, 7.0, 9.0, 10.0, 7.0, 3.0, 1.5, 0.5, 0.0],
    "hosteleria": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 1.0, 1.5, 3.0, 4.0, 5.0,
                   6.0, 9.0, 7.0, 4.0, 4.0, 5.0, 6.0, 7.0, 12.0, 14.0, 8.0, 2.5],
    "servicios": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 3.0, 6.0, 12.0, 14.0, 12.0,
                  8.0, 7.0, 6.0, 5.0, 5.0, 5.0, 5.0, 3.0, 1.5, 1.0, 0.5, 0.0],
    "salud": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 2.0, 6.0, 13.0, 14.0, 12.0,
              9.0, 7.0, 6.0, 5.0, 5.0, 5.0, 5.0, 3.0, 1.5, 1.0, 0.5, 0.0],
    "paseo": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0,
              6.0, 5.0, 4.0, 4.0, 5.0, 7.0, 9.0, 9.0, 10.0, 8.0, 4.0, 1.5],
}

#: Los perfiles se normalizan a 100 al cargar el módulo: así el reparto por horas
#: siempre suma el total del día, aunque alguien edite la tabla a mano.
for _motivo, _serie in list(HOURLY.items()):
    _total = sum(_serie)
    HOURLY[_motivo] = [round(v * 100.0 / _total, 4) for v in _serie]

#: Las horas de cada motivo son un supuesto; el total de la ciudad, no: se mide con móviles. Se ajusta cada
#: hora para que la suma de los motivos dé la curva medida, sin cambiar cuántos viajes hace cada uno.
for _h in range(6):       # de madrugada, los que salen de los bares y, luego, los que entran a trabajar
    for _motivo, _peso in (("hosteleria", (.3, .3, .2, .1, .02, 0)), ("paseo", (.2, .15, .1, .05, .02, .02)),
                           ("trabajo", (.02, .02, .03, .06, .2, .9))):
        HOURLY[_motivo][_h] = _peso[_h]
_REAL = datos.MOVILIDAD["horas"]
for _ in range(60):
    for _h in range(24):
        _hay = sum(TRIP_RATES[m] * HOURLY[m][_h] for m in HOURLY) / sum(TRIP_RATES.values())
        for _motivo in HOURLY:
            HOURLY[_motivo][_h] *= _REAL[_h] / _hay
    for _motivo, _serie in HOURLY.items():
        _total = sum(_serie)
        HOURLY[_motivo] = [v * 100.0 / _total for v in _serie]
HOURLY = {m: [round(v, 4) for v in s] for m, s in HOURLY.items()}

#: Weekend redistribution: multipliers applied to the weekday trip rates.
WEEKEND_RATES = {
    "trabajo": 0.12, "colegio": 0.02, "compra_diaria": 1.15, "compra_ocio": 1.45,
    "hosteleria": 1.55, "servicios": 0.35, "salud": 0.25, "paseo": 1.7,
}

#: Personas y metros de un local corriente cuando OSM no dice nada.
ECONOMICS = {
    "supermercado": (14, 800), "panaderia": (3, 90), "moda": (3, 120), "hogar": (3, 150),
    "hosteleria": (4, 110), "servicios_personales": (2, 55), "salud": (4, 110), "banca": (5, 180),
    "automocion": (5, 300), "ocio_cultura": (3, 200), "educacion": (14, 900), "alimentacion_otros": (2, 60),
    "otros_comercio": (2, 90), "administracion": (8, 400), "alojamiento": (6, 400), "oficinas": (8, 200),
}

#: €/m² y mes de un local, ajustado a los anuncios que se pudieron situar en su calle (idealista, dic-2026):
#: base para 120 m² en una calle de 2.000 peatones al día. Lo recalcula ``scripts/alquiler.py``.
ALQUILER = {**{k: datos.ALQUILER[k] for k in ("base", "metros", "paso")}, "min": 2.5, "max": 20.0}

CATEGORY_LABEL = {
    "supermercado": "Supermercado / alimentación",
    "panaderia": "Panadería y dulces",
    "moda": "Moda y complementos",
    "hogar": "Hogar, electrónica y bricolaje",
    "hosteleria": "Bares, cafeterías y restaurantes",
    "servicios_personales": "Servicios personales",
    "salud": "Salud y farmacia",
    "banca": "Banca y seguros",
    "automocion": "Automoción",
    "ocio_cultura": "Ocio y cultura",
    "educacion": "Educación",
    "alimentacion_otros": "Otros de alimentación",
    "otros_comercio": "Otro comercio",
    "administracion": "Administración y servicios públicos",
    "alojamiento": "Alojamiento",
    "oficinas": "Oficinas y empresas",
}


def building_weight(kind: str, levels: float | None, area_m2: float) -> float:
    """Dwellings proxy for a building: footprint area x estimated floors."""
    if kind in {"industrial", "retail", "commercial", "school", "public", "ruins",
                "roof", "transformer_tower", "warehouse", "church", "garage",
                "garages", "service", "hospital", "civic", "farm_auxiliary"}:
        return 0.0
    default = ASSUMPTIONS["levels_default"].get(kind, 2.0)
    floors = levels if levels else default
    return max(area_m2, 20.0) * max(floors, 1.0)


@dataclass
class Business:
    id: str
    name: str
    category: str
    osm_kind: str
    osm_value: str
    lat: float
    lon: float
    x: float
    y: float
    zone: int = -1
    employees: float = 0.0
    visits: float = 0.0
    revenue: float = 0.0
    street: str | None = None
    passing: float = 0.0
    tags: dict = field(default_factory=dict)

    sector: str | None = None       # actividad del INE; None si no vende al público


def employees_for(category: str, tags: dict | None = None) -> float:
    base = ECONOMICS.get(category, (2, 90))[0]
    if tags:
        if tags.get("shop") == "supermarket" or tags.get("brand") in {
                "Mercadona", "Lidl", "Carrefour", "Aldi", "Dia", "Alcampo", "Consum"}:
            return 30.0
        if tags.get("amenity") == "hospital":
            return 400.0
        if tags.get("amenity") == "school":
            return 40.0
    return float(base)
