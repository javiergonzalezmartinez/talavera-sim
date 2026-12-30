"""Qué sector del INE le toca a cada local de OpenStreetMap y cuánto vende uno normal.

La tabla ``VENTAS`` son las ventas medias de un local en Castilla-La Mancha en 2024, llevadas a
euros de noviembre de 2026, y cuántos locales debería haber en Talavera por su población.
"""
from __future__ import annotations

from . import datos

#: Etiqueta de OSM → actividad de ``datos.INE["ventas_local"]``.
POR_ETIQUETA = {
    "bar": "bar", "biergarten": "bar", "pub": "bar", "cafe": "bar", "nightclub": "bar",
    "restaurant": "restaurante", "fast_food": "restaurante", "ice_cream": "restaurante",
    "supermarket": "supermercado", "convenience": "supermercado", "frozen_food": "alimentacion",
    "butcher": "carniceria", "deli": "alimentacion", "greengrocer": "fruteria", "seafood": "alimentacion",
    "bakery": "panaderia", "pastry": "panaderia", "confectionery": "panaderia",
    "alcohol": "bebidas", "health_food": "alimentacion", "tobacco": "estanco",
    "variety_store": "bazar", "mall": "bazar", "gift": "otro_comercio", "pottery": "otro_comercio",
    "clothes": "ropa", "baby_goods": "ropa", "fashion_accessories": "ropa", "bag": "calzado", "shoes": "calzado",
    "jewelry": "joyeria", "watches": "joyeria", "sports": "deportes", "fabric": "textil_hogar",
    "tailor": "reparacion", "sewing": "textil_hogar", "curtain": "textil_hogar", "household_linen": "textil_hogar",
    "cosmetics": "cosmetica", "perfumery": "cosmetica", "hairdresser_supply": "cosmetica", "herbalist": "alimentacion",
    "pharmacy": "farmacia", "medical_supply": "ortopedia", "hearing_aids": "ortopedia",
    "optician": "otro_comercio", "optometrist": "otro_comercio", "dentist": "dentista", "clinic": "medico",
    "doctors": "medico", "physiotherapist": "sanitario", "podiatrist": "sanitario", "psychotherapist": "sanitario",
    "therapist": "sanitario", "alternative": "sanitario", "veterinary": "veterinario",
    "florist": "flores_mascotas", "pet": "flores_mascotas", "agrarian": "flores_mascotas", "pet_grooming": "peluqueria",
    "hardware": "ferreteria", "paint": "ferreteria", "flooring": "ferreteria", "fireplace": "ferreteria",
    "furniture": "muebles", "bed": "muebles", "kitchen": "muebles", "lighting": "muebles", "houseware": "muebles",
    "interior_decoration": "muebles", "appliance": "electrodomesticos", "electronics": "electrodomesticos",
    "computer": "informatica", "mobile_phone": "telefonia", "telecommunication": "telefonia",
    "books": "libreria", "stationery": "papeleria", "kiosk": "papeleria", "toys": "juguetes",
    "video_games": "juguetes", "second_hand": "segunda_mano", "pawnbroker": "segunda_mano",
    "hairdresser": "peluqueria", "beauty": "peluqueria", "tattoo": "peluqueria",
    "dry_cleaning": "tintoreria", "laundry": "tintoreria", "shoe_repair": "reparacion", "key_cutter": "reparacion",
    "repair": "reparacion", "electronics_repair": "reparacion", "dressmaker": "reparacion", "clockmaker": "reparacion",
    "car_repair": "taller", "car_wash": "taller", "car": "concesionario", "car_parts": "recambios",
    "motorcycle": "motos", "motorcycle_repair": "motos", "bicycle": "deportes", "fuel": "gasolinera",
    "driving_school": "academia", "language_school": "academia", "dance": "academia",
    "fitness_centre": "gimnasio", "estate_agent": "inmobiliaria", "travel_agency": "viajes",
    "consulting": "consultoria", "tax_advisor": "consultoria", "financial_advisor": "consultoria",
    "guest_house": "alojamiento", "photo": "otro_comercio",
}
#: Comercio sin actividad propia en la tabla: «otro comercio de artículos nuevos».
RESTO_COMERCIO = "otro_comercio"
CATEGORIAS_CON_VENTAS = {"otros_comercio", "hogar", "moda", "alimentacion_otros"}


def sector_de(categoria: str, etiqueta: str) -> str | None:
    """Actividad del INE de un local, o None si no vende al público (colegios, juzgados, bancos…)."""
    return POR_ETIQUETA.get(etiqueta) or (RESTO_COMERCIO if categoria in CATEGORIAS_CON_VENTAS else None)


VENTAS = {k: v["ventas"] * datos.IPC_2024 for k, v in datos.INE["ventas_local"].items()}
#: Personas que trabajan, como poco, en una tienda pequeña.
PEQUENO = 1.5
#: Personas que trabajan en un local medio de la región.
OCUPADOS = {k: v["ocupados"] for k, v in datos.INE["ventas_local"].items()}
#: Locales que tocan a un municipio como Talavera por su población y su densidad de empresas.
LOCALES = {k: v["locales_clm"] / datos.POB_CLM * datos.POB_MUNICIPIO * datos.DENSIDAD
           for k, v in datos.INE["ventas_local"].items()}


def mercado(sector: str, hay: int) -> float:
    """Cuántos locales medios caben en lo que gasta la ciudad.

    Si hay menos de los que tocan por población, los que tocan: faltan por dibujar. Si hay más, es que la ciudad
    atrae a gente de fuera en esa actividad, pero no tanto como para que todos vendan la media: se toma el punto
    medio (geométrico). Así las tiendas de ropa y los restaurantes cuadran con lo que gastan los hogares.
    """
    tocan = LOCALES[sector]
    return tocan if hay <= tocan else (tocan * hay) ** 0.5
