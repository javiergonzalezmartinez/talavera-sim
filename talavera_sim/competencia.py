"""Lo que ya hay del mismo tipo en la calle y dónde está el rival más cercano.

El modelo ya descuenta a los rivales cuando reparte el gasto de la ciudad
(``mercado.competidores``): para cada tipo suma los locales del mapa que hacen lo mismo y les quita
parte de la tarta. Lo que faltaba era verlo local por local, al lado de lo que deja cada anuncio:
cuántos de ese mismo tipo tiene ya su calle y a qué distancia está el más próximo.

Los locales son los del mapa que usa el modelo: OpenStreetMap más los de Overture Maps que OSM no
tiene, menos los que han cerrado (``datos.LOCALES``). La distancia se mide en línea recta desde el
punto de la calle que usa el modelo, no desde el portal del anuncio, y se redondea a 10 m: las
coordenadas de un local del mapa no dan para más precisión.
"""
from __future__ import annotations

import math

#: Un local del mapa «es del mismo tipo» si su actividad es la que el catálogo marca como rival
#: directo (peso 1). Los pesos menores son competencia parcial y no cuentan como un igual.
PESO_DIRECTO = 1.0
#: Redondeo de las distancias, en metros.
PASO = 10


def claves(tipo: dict) -> list[tuple[str, str | None]]:
    """Las actividades que son «el mismo tipo»: (sector del INE, etiqueta de OSM o None)."""
    fuera = []
    for clave, peso in tipo.get("compite", {}).items():
        if peso != PESO_DIRECTO:
            continue
        sector, _, etiqueta = clave.partition(":")
        fuera.append((sector, etiqueta or None))
    return fuera


def _aparte(tipo: dict, sector: str) -> set[str]:
    """Las etiquetas de ese sector que el catálogo ya cuenta por su cuenta."""
    return {c.partition(":")[2] for c in tipo.get("compite", {}) if c.startswith(sector + ":")}


def rivales(tipo: dict, city) -> list:
    """Los locales del mapa que ya hacen lo mismo que ese tipo, sin repetir ninguno."""
    claves_ = claves(tipo)
    vistos: set[str] = set()
    fuera = []
    for sector, etiqueta in claves_:
        # «bar» a secas no vuelve a contar los pubs que ya van con su propia etiqueta
        aparte = _aparte(tipo, sector) if etiqueta is None else set()
        for b in city.businesses:
            if b.id in vistos or b.sector != sector:
                continue
            if (b.osm_value == etiqueta) if etiqueta else (b.osm_value not in aparte):
                vistos.add(b.id)
                fuera.append(b)
    return fuera


def en_la_calle(tipo: dict, city, x: float, y: float, calle: str | None) -> dict:
    """Cuántos rivales tiene ya esa calle, cuántos hay en el mapa y dónde está el más cercano.

    ``x`` e ``y`` son el punto de la calle en metros (el mismo que usa el motor para el paso).

    Los tipos que venden a empresas (consultoría, coworking) no tienen rivales de calle en el
    catálogo: su gasto no se reparte por el que pasa, así que no hay nada que contar.
    """
    if not claves(tipo):
        return {"n_calle": 0, "n_ciudad": 0, "cerca": None, "b2b": True}
    todos = rivales(tipo, city)
    en_calle = sum(1 for b in todos if calle and b.street == calle)
    cerca = None
    if todos:
        b = min(todos, key=lambda b: (b.x - x) ** 2 + (b.y - y) ** 2)
        d = math.hypot(b.x - x, b.y - y)
        cerca = {"m": max(PASO, int(round(d / PASO) * PASO)), "calle": b.street}
    return {"n_calle": en_calle, "n_ciudad": len(todos), "cerca": cerca}
