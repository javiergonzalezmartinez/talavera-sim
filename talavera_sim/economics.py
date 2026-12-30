"""Population allocation and business economics for the Talavera simulator.

Every number that is not read from OpenStreetMap or from an official statistic is
an explicit assumption, collected in ``ASSUMPTIONS`` so the model can be audited.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Grounded inputs
# --------------------------------------------------------------------------

#: INE padrón, 1 Jan 2026 (table 2902): municipality of Talavera de la Reina.
POP_MUNICIPALITY_INE_2026 = 84_757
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

ASSUMPTIONS = {
    "employment_rate": 0.42,          # share of residents with a job
    "student_rate": 0.15,             # share of residents in school/university on a weekday
    "detour_factor": 1.25,            # network distance / straight-line distance
    "levels_default": {"apartments": 4.0, "residential": 3.0, "terrace": 2.0,
                       "detached": 1.5, "house": 1.5, "yes": 2.5, "commercial": 3.0},
    "dwellings_per_100m2_gross": 1.0,  # not used directly; population is scaled to the INE total
    "visitor_share": 0.03,            # day visitors per resident (tourism, comarca, shopping trips from outside)
    "weather_wet_factor": 0.72,       # footfall multiplier on a rainy day
    "sunday_factor": 0.45,            # footfall multiplier on Sunday vs a normal weekday
}

#: One-way pedestrian trip legs per resident per weekday, by purpose.
TRIP_RATES = {
    # Calibrado con el reparto modal del PMUS de Talavera (2024): solo el 10,23% de los
    # desplazamientos al trabajo son a pie, así que el peso se mueve del trabajo a la
    # compra, la hostelería y el paseo manteniendo el total de viajes a pie.
    "trabajo": 0.09,
    "colegio": 0.16,
    "compra_diaria": 0.40,
    "compra_ocio": 0.20,
    "hosteleria": 0.26,
    "servicios": 0.18,
    "salud": 0.06,
    "paseo": 0.29,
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

#: Weekend redistribution: multipliers applied to the weekday trip rates.
WEEKEND_RATES = {
    "trabajo": 0.12, "colegio": 0.02, "compra_diaria": 1.15, "compra_ocio": 1.45,
    "hosteleria": 1.55, "servicios": 0.35, "salud": 0.25, "paseo": 1.7,
}

#: Business economics. Ticket = average spend per paying visit (EUR); conv = share of
#: visits that buy; employees and m2 are typical sizes; rent is EUR/m2/month by zone class.
ECONOMICS = {
    # category: (employees, ticket, conversion, m2)
    "supermercado": (14, 22.0, 0.86, 800),
    "panaderia": (3, 6.0, 0.92, 90),
    "moda": (3, 42.0, 0.22, 120),
    "hogar": (3, 48.0, 0.25, 150),
    "hosteleria": (4, 12.0, 0.95, 110),
    "servicios_personales": (2, 18.0, 0.85, 55),
    "salud": (4, 35.0, 0.90, 110),
    "banca": (5, 0.0, 0.0, 180),
    "automocion": (5, 95.0, 0.35, 300),
    "ocio_cultura": (3, 9.0, 0.90, 200),
    "educacion": (14, 0.0, 0.0, 900),
    "alimentacion_otros": (2, 12.0, 0.90, 60),
    "otros_comercio": (2, 20.0, 0.40, 90),
    "administracion": (8, 0.0, 0.0, 400),
    "alojamiento": (6, 65.0, 1.00, 400),
    "oficinas": (8, 0.0, 0.0, 200),
}

#: Gross margin applied to turnover to estimate the shop's contribution.
MARGIN = {
    "supermercado": 0.24, "panaderia": 0.35, "moda": 0.50, "hogar": 0.45,
    "hosteleria": 0.65, "servicios_personales": 0.60, "salud": 0.45, "banca": 0.0,
    "automocion": 0.25, "ocio_cultura": 0.55, "educacion": 0.0,
    "alimentacion_otros": 0.30, "otros_comercio": 0.40, "administracion": 0.0,
    "alojamiento": 0.55, "oficinas": 0.0,
}

#: Monthly rent EUR/m2 by street class (assumption calibrated to Spanish mid-size city).
# Cifra de negocios por persona ocupada en «Actividades profesionales, científicas y técnicas»:
# 135.525 M€ / 1.169.535 ocupados = 115.880 € (INE, Estadística Estructural de Empresas, sector
# Servicios, año 2024, nota de prensa de 31-3-2026).
INGRESOS_POR_OCUPADO_PROF = 115880.0
RENT_FAMILIAR = 4.5   # €/m²·mes: cuarto más barato de los anuncios reales (idealista, dic-2026)
RENT = {"centro": 13.0, "eje": 9.5, "barrio": 6.5, "periferia": 4.5, "poligono": 3.5}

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

    def economics(self):
        return ECONOMICS.get(self.category, (2, 20.0, 0.4, 90))


def employees_for(category: str, tags: dict | None = None) -> float:
    base = ECONOMICS.get(category, (2, 20.0, 0.4, 90))[0]
    if tags:
        if tags.get("shop") == "supermarket" or tags.get("brand") in {
                "Mercadona", "Lidl", "Carrefour", "Aldi", "Dia", "Alcampo", "Consum"}:
            return 30.0
        if tags.get("amenity") == "hospital":
            return 400.0
        if tags.get("amenity") == "school":
            return 40.0
    return float(base)


def revenue_of(visits: float, category: str) -> float:
    _, ticket, conv, _ = ECONOMICS.get(category, (2, 20.0, 0.4, 90))
    return visits * conv * ticket
