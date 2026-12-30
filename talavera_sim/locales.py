"""Los locales que OpenStreetMap no tiene y cuánta gente trabaja en cada uno.

La lista sale de Overture Maps Places (``scripts/locales_overture.py``). El INE dice cuánta gente trabaja en
cada actividad. A las cadenas grandes se les pone una cifra de trabajo, porque un hipermercado no compite como
la tienda de la esquina, y el resto de la plantilla se reparte entre los demás locales.
"""
from __future__ import annotations

import re

from . import datos, sectores
from . import economics as eco

#: Cadena: patrón del nombre, cómo se llama, etiqueta de OSM (o None si depende) y personas por tienda.
CADENAS = [
    (r"\bcarrefour express\b", "carrefour express", "supermarket", 5),
    (r"^(hiper(mercado)? )?carrefour\b", "carrefour", "supermarket", 120),
    (r"\bmercadona\b", "mercadona", "supermarket", 45), (r"\blidl\b", "lidl", "supermarket", 18),
    (r"\baldi\b", "aldi", "supermarket", 12), (r"\bahorramas\b", "ahorramas", "supermarket", 25),
    (r"\bsupeco\b", "supeco", "supermarket", 22), (r"\bfroiz\b", "froiz", "supermarket", 18),
    (r"^(maxi |supermercados? )?dia( espana)?$", "dia", "supermarket", 7), (r"\beroski\b", "eroski", "supermarket", 8),
    (r"\bprimaprix\b", "primaprix", "supermarket", 6), (r"\bsupercor\b", "supercor", "convenience", 4),
    (r"\bcash ecofamilia\b", "cash ecofamilia", "supermarket", 7), (r"\bmerkocash\b|\bcash godoy\b", "merkocash", "supermarket", 7),
    (r"^supermercado el corte ingles", "super el corte ingles", "supermarket", 25),
    (r"^(el corte ingles|eci)( talavera( de la reina)?)?$", "el corte ingles", "clothes", 25),
    (r"\bprimark\b", "primark", "clothes", 50), (r"^h m\b", "h&m", "clothes", 15), (r"^c a$", "c&a", "clothes", 12),
    (r"\bkiabi\b", "kiabi", "clothes", 14), (r"\blefties\b", "lefties", "clothes", 14),
    (r"\b(bershka|stradivarius|pull bear|springfield|cortefiel|mango|pepco|sprinter)\b", None, None, 8),
    (r"\bdecathlon\b", "decathlon", "sports", 25), (r"\bdeichmann\b", "deichmann", "shoes", 7),
    (r"\bmcdonald|\bburger king\b", None, "fast_food", 25), (r"\b(foster s|vips|ginos|100 montaditos|kfc|telepizza)\b", None, None, 12),
    (r"\bmedia ?markt\b", "mediamarkt", "electronics", 30), (r"\bbrico(mart|depot|centro)\b|\bleroy\b", None, "hardware", 15),
]
#: De estas solo hay una en la ciudad: si el catálogo trae varias fichas, vale la mejor.
UNICAS = {"carrefour", "el corte ingles", "super el corte ingles", "primark", "h&m", "c&a", "decathlon", "mediamarkt",
          "kiabi", "lefties", "froiz", "supeco"}
#: Personas de lo que el INE no mide como local que vende: colegios, bancos, parques…
SIN_VENTA = {"lawyer": 2, "architect": 2, "insurance": 2, "bank": 5, "copyshop": 2, "music_school": 3, "cinema": 12}


def limpio(nombre: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", (nombre or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def cadena(nombre: str) -> tuple[str, str | None, int] | None:
    """(nombre canónico, etiqueta, personas) si es una tienda de una cadena grande."""
    s = limpio(nombre)
    for patron, canon, etiqueta, gente in CADENAS:
        if m := re.search(patron, s):
            return canon or m[0], etiqueta, gente
    return None


def personas(nombre: str, categoria: str, etiqueta: str, sector: str | None, tags: dict | None = None) -> float:
    c = cadena(nombre)
    if c and c[1] in (None, etiqueta):   # la agencia de viajes de El Corte Inglés no es El Corte Inglés
        return float(c[2])
    if sector:
        return datos.INE["ventas_local"][sector]["ocupados"]
    return float(SIN_VENTA.get(etiqueta) or eco.employees_for(categoria, tags))


#: El centro comercial Los Alfares tiene su propio aparcamiento: parte de los que vienen de fuera entra por ahí.
ALFARES = (2883.0, -65.0)


def ajusta_plantillas(locales: list) -> None:
    """La media del INE ya cuenta a las cadenas: sin ellas, los demás son más pequeños."""
    for sector, ocupados in sectores.OCUPADOS.items():
        suyos = [b for b in locales if b.sector == sector]
        grandes = [b for b in suyos if es_cadena(b)]
        if not grandes:
            continue
        resto = [b for b in suyos if not es_cadena(b)]
        hay = max(len(suyos), sectores.LOCALES[sector]) - len(grandes)
        queda = sectores.mercado(sector, len(suyos)) * ocupados - sum(b.employees for b in grandes)
        for b in resto:
            b.employees = round(min(ocupados, max(sectores.PEQUENO, queda / hay)), 2)


def es_cadena(b) -> bool:
    c = cadena(b.name)
    return bool(c) and c[1] in (None, b.osm_value)


def completa(city) -> None:
    """Añade a la ciudad los locales de Overture, quita los que han cerrado y pone a cada uno su tamaño."""
    lista = datos.LOCALES
    fuera = {b["id"] for b in lista["osm_cerrados"]}
    quedan = [b for b in city.businesses if b.id not in fuera and not b.id.startswith("v")]
    for l in lista["nuevos"]:
        lat, lon = city.proj.to_latlon(l["x"], l["y"])
        quedan.append(eco.Business(
            id=l["id"], name=l["n"], category=l["c"], osm_kind=l["o"], osm_value=l["t"], lat=lat, lon=lon,
            x=l["x"], y=l["y"], sector=sectores.sector_de(l["c"], l["t"])))
    for b in quedan:
        b.employees = personas(b.name, b.category, b.osm_value, b.sector, b.tags)
        b.street, b.tags = None, {k: v for k, v in b.tags.items() if k != "_seg"}
    ajusta_plantillas(quedan)
    city.businesses = quedan
    if lista["nuevos"] and not any(t["name"] == "Los Alfares" for t in city.transit):
        lat, lon = city.proj.to_latlon(*ALFARES)
        city.transit.append({"kind": "parking", "name": "Los Alfares", "lat": lat, "lon": lon})
    for z in city.zones.values():
        z.businesses = []
    for i, b in enumerate(quedan):
        city._zone(b.x, b.y).businesses.append(i)
    city._assign_business_streets()
    for z in city.zones.values():
        z.jobs = sum(city.businesses[i].employees for i in z.businesses)
    city._attach_nodes()
