"""Locales de Talavera que OpenStreetMap no tiene, del catálogo abierto Overture Maps Places.

Uso:  pip install duckdb && python3 scripts/locales_overture.py [edición]

Overture sale una vez al mes y junta datos de Meta, Microsoft, Foursquare y las propias cadenas
(licencias CDLA Permissive 2.0 y Apache 2.0). Aquí se quitan los cerrados, los repetidos, los que solo
salen de un registro de empresas (su dirección es la fiscal, no una tienda) y los que ya están en el mapa.
Escribe ``datos/locales_overture.json``. Comparar dos ediciones no sirve para saber qué ha abierto: de un mes a
otro aparecen cientos de fichas porque cambia el catálogo, no la ciudad. Para eso está ``scripts/borme.py``.
"""
from __future__ import annotations

import collections
import difflib
import json
import math
import os
import re
import sys
import urllib.request

from talavera_sim import economics as eco
from talavera_sim import locales, osm
from talavera_sim.geo import Projection

CUBO = "https://overturemaps-us-west-2.s3.amazonaws.com/"
CAJA = (-4.92, -4.76, 39.92, 40.00)
SALIDA = "datos/locales_overture.json"
CONFIANZA = 0.6
CONFIANZA_CADENA = 0.3      # de una cadena conocida basta con una mención: Primark abrió en junio de 2026
#: Direcciones que no son una calle: el centro comercial de la carretera y los grandes almacenes.
LUGARES = [(r"(\bc\.? ?c\.?|centro comercial|carrefour|“)[ ,.]*(los )?alfares|\bn-? ?v ?a?\b|nacional v\b|\bkm\.? ?1[01]4\b", (2883.0, -65.0)),
           (r"el corte ingl[eé]s", (450.0, -95.0))]

#: Categoría de Overture → etiqueta de OpenStreetMap. Lo que no está aquí no se usa.
ETIQUETA = {
    "amenity:restaurant": "restaurant buffet_restaurant steakhouse caterer",
    "amenity:fast_food": "fast_food_restaurant burger_restaurant chicken_restaurant sandwich_shop food_delivery_service",
    "amenity:cafe": "cafe coffee_shop cafeteria tea_room breakfast_and_brunch_restaurant",
    "amenity:bar": "bar tapas_bar beer_bar brewery sports_bar beer_garden dive_bar lounge",
    "amenity:pub": "pub cocktail_bar", "amenity:nightclub": "dance_club nightlife_venue",
    "amenity:ice_cream": "ice_cream_shop",
    "shop:supermarket": "superstore warehouse_club_store",
    "shop:convenience": "grocery_store convenience_store korean_grocery_store international_grocery_store "
                        "food_and_beverage_store ethical_grocery_store",
    "shop:butcher": "butcher_shop", "shop:greengrocer": "produce_store", "shop:seafood": "fish_market seafood_market",
    "shop:deli": "delicatessen dairy_store cheese_shop", "shop:health_food": "health_food_store herb_and_spice_store",
    "shop:alcohol": "beer_wine_spirits_store liquor_store wine_store", "shop:tobacco": "tobacco_shop",
    "shop:bakery": "bakery", "shop:pastry": "dessert_shop candy_store",
    "shop:clothes": "clothing_store womens_clothing_store mens_clothing_store childrens_clothing_store fashion_boutique "
                    "fashion_and_apparel_store lingerie_store bridal_shop costume_store outlet_store clothing_company "
                    "baby_gear_and_nursery_store",
    "shop:fashion_accessories": "fashion_accessories_store", "shop:shoes": "shoe_store", "shop:bag": "luggage_store",
    "shop:jewelry": "jewelry_store watch_store", "shop:sports": "sporting_goods_store sportswear_store "
                                                              "hunting_and_fishing_store",
    "shop:bicycle": "bike_store", "shop:fabric": "fabric_store", "shop:household_linen": "linen_store "
                                                                                    "bedding_and_bath_store",
    "shop:cosmetics": "cosmetics_and_fragrance_store beauty_supply_store",
    "amenity:pharmacy": "pharmacy drugstore", "shop:optician": "eyewear_store optometry vision_or_eye_care_clinic",
    "shop:hearing_aids": "hearing_aid_store",
    "amenity:dentist": "dental_clinic general_dentistry cosmetic_dentistry orthodontics pediatric_dentistry periodontics",
    "healthcare:clinic": "outpatient_care_facility public_health_clinic health_care diagnostic_imaging "
                         "obstetrics_and_gynecology psychiatry endocrinology ear_nose_and_throat ophthalmology medical_spa",
    "healthcare:doctors": "doctors_office", "healthcare:physiotherapist": "physical_therapy rehabilitation_center",
    "healthcare:podiatrist": "podiatry", "healthcare:psychotherapist": "psychology psychotherapy child_psychiatry",
    "healthcare:alternative": "complementary_and_alternative_medicine acupuncture naturopathic_medicine massage_therapy "
                              "nutrition_service speech_therapy",
    "amenity:veterinary": "veterinarian", "shop:pet": "pet_store", "shop:pet_grooming": "pet_groomer",
    "shop:florist": "florist flowers_and_gifts_store nursery_and_gardening_store",
    "shop:hairdresser": "hair_salon barber hair_stylist",
    "shop:beauty": "beauty_salon spa personal_or_beauty_service laser_hair_removal tanning_salon nail_salon",
    "shop:tattoo": "tattoo_and_piercing", "shop:laundry": "laundromat", "shop:dry_cleaning": "dry_cleaning",
    "shop:tailor": "sewing_and_alterations", "shop:key_cutter": "key_and_locksmith",
    "shop:car_repair": "automotive_repair automotive_service auto_electrical_repair auto_glass_service auto_body_shop "
                       "tire_dealer_and_repair tire_shop auto_detailing brake_service_and_repair auto_restoration_service "
                       "auto_customization truck_and_industrial_vehicle_services",
    "amenity:car_wash": "car_wash", "shop:car": "auto_dealer used_auto_dealer truck_dealer",
    "shop:car_parts": "auto_parts_store", "shop:motorcycle": "motorcycle_dealer", "amenity:fuel": "gas_station",
    "shop:hardware": "hardware_store building_supply_store home_improvement_store lumber_store electrical_supply_store "
                     "bathroom_fixture_store", "shop:paint": "paint_store",
    "shop:furniture": "furniture_store", "shop:houseware": "home_goods_store home_decor_store",
    "shop:lighting": "lighting_store", "shop:curtain": "carpet_store",
    "shop:appliance": "appliance_store", "shop:electronics": "electronics_store",
    "shop:mobile_phone": "mobile_phone_store", "shop:computer": "computer_store it_service_and_computer_repair",
    "shop:books": "bookstore books_music_and_video_store", "shop:stationery": "business_office_supplies_and_stationery "
                                                                               "office_supply_store",
    "shop:toys": "toy_store video_and_video_game_rental", "shop:gift": "gift_shop",
    "shop:second_hand": "second_hand_store", "shop:pawnbroker": "pawn_shop gold_buyer",
    "shop:variety_store": "discount_store", "shop:lottery": "lottery_vendor", "shop:copyshop": "printing_service",
    "shop:travel_agency": "travel_agent travel_service tour_operator",
    "leisure:fitness_centre": "gym sport_or_fitness_facility martial_arts_club yoga_studio pilates_studio boot_camp",
    "amenity:driving_school": "driving_school", "amenity:language_school": "language_school tutoring_service",
    "amenity:music_school": "music_school art_school cooking_school", "leisure:dance": "dance_studio",
    "office:estate_agent": "real_estate_agent real_estate_service commercial_real_estate property_management",
    "office:lawyer": "attorney_or_law_firm legal_service business_law notary_public",
    "office:tax_advisor": "accountant tax_service", "office:consulting": "business_consulting",
    "office:architect": "architect architectural_designer", "office:insurance": "insurance_agency health_insurance_office",
    "amenity:bank": "bank bank_or_credit_union credit_union", "tourism:hotel": "hotel lodging",
    "tourism:hostel": "hostel", "amenity:cinema": "movie_theater",
}
DE_TAXONOMIA = {c: e for e, cs in ETIQUETA.items() for c in cs.split()}
#: Cuando la categoría es vaga o falta, a veces lo dice el nombre.
POR_NOMBRE = [(r"\bpeluquer|\bestilistas?\b|\bbarber", "shop:hairdresser"), (r"\best[eé]tica\b", "shop:beauty"),
              (r"\bfarmacia\b", "amenity:pharmacy"), (r"\bdental\b|\bdentista", "amenity:dentist"),
              (r"\bveterinari", "amenity:veterinary"), (r"\bcarnicer", "shop:butcher"), (r"\bfruter", "shop:greengrocer"),
              (r"\bpanader", "shop:bakery"), (r"\bpasteler", "shop:pastry"), (r"\bcongelados\b", "shop:frozen_food"),
              (r"\bflorister|\bflores\b", "shop:florist"), (r"\banimales\b|\bmascotas\b", "shop:pet"),
              (r"\btaller(es)? (mec|auto)|\bneum[aá]ticos\b", "shop:car_repair"), (r"\bferreter", "shop:hardware"),
              (r"\bzapater|\bcalzados\b", "shop:shoes"), (r"\bjoyer", "shop:jewelry"), (r"\b[oó]pticas?\b", "shop:optician"),
              (r"\bmuebles\b", "shop:furniture"), (r"\blibrer|\bpapeler", "shop:books"), (r"\binmobiliaria\b", "office:estate_agent"),
              (r"\babogad", "office:lawyer"), (r"\basesor[ií]a\b|\bgestor[ií]a\b", "office:tax_advisor"),
              (r"\bfisioterapia\b", "healthcare:physiotherapist"), (r"\bautoescuela\b", "amenity:driving_school"),
              (r"\bcafeter", "amenity:cafe"), (r"\bcervecer|^bar\b", "amenity:bar"), (r"\brestaurante\b", "amenity:restaurant")]
VAGAS = {None, "shopping", "professional_service", "food_and_drink", "arts_and_entertainment", "retail", "home_service",
         "business_to_business", "corporate_or_business_office", "social_or_community_service"}
#: Hosteleros y comida cambian de etiqueta de una fuente a otra: son el mismo local si se llaman igual.
MUY_CERCA, CERCA = 60.0, 150.0


sin_tildes = locales.limpio
#: Lo que dice el nombre manda sobre la categoría cuando es así de claro. None: no es una tienda.
MANDA_NOMBRE = [(r"punto de recarga|butano|gas[oó]leos|auchan|caprabo|consum\b|casbega|distribuciones", None),
                (r"estaci[oó]n de servicio|\be\.?s\.? |gasoliner|^cepsa$|^bp$|ballenoil", "amenity:fuel"),
                (r"\bjoyer", "shop:jewelry"), (r"\borange\b|vodafone|movistar|yoigo|phone", "shop:mobile_phone"),
                (r"\bfruter[ií]a|^frutas", "shop:greengrocer"), (r"\barreglos\b", "shop:tailor")]
#: Quien firma con su nombre: el modelo solo necesita saber qué es y dónde está.
SIN_NOMBRE = {"lawyer": "Despacho de abogados", "architect": "Estudio de arquitectura", "tax_advisor": "Asesoría",
              "consulting": "Consultoría", "psychotherapist": "Consulta de psicología", "doctors": "Consulta médica",
              "podiatrist": "Clínica del pie", "physiotherapist": "Fisioterapia", "alternative": "Terapias",
              "insurance": "Oficina de seguros"}
NOMBRES = set("""ana antonio angel angela andres alberto alfonso alejandro alvaro beatriz begona belen carlos carmen carolina
cesar concepcion cristina cristobal daniel david diego dolores eduardo elena emilio enrique ernesto esther eva felix fernando
felipe francisco gema gloria gregorio guillermo gonzalo ignacio irene isabel ivan jaime javier jesus joaquin jorge jose juan
julia julian julio laura leandro lorenzo lucia luis manuel mar marcos maria mario marta mercedes miguel miriam monica natalia
natividad nuria oscar pablo patricia paula pedro pilar purificacion rafael ramon raquel raul ricardo roberto rocio rosa ruben
sandra santiago sara sergio silvia sofia sonia susana teresa tomas veronica vicente victor yolanda""".split())


def es_persona(nombre: str) -> bool:
    """«Pilar Domínguez Navarro» sí; «Joyería Villarreal» o «Rosa Cano» (dos palabras, un rótulo), no."""
    p = [w for w in sin_tildes(nombre).split() if w not in ("de", "del", "la", "las", "los", "y")]
    return 3 <= len(p) <= 4 and any(w in NOMBRES for w in p) and sum(
        w in NOMBRES or w.endswith("ez") or w in APELLIDOS for w in p) >= 2


APELLIDOS = set("corrochano moreno garcia martin navarro solana ruiz diaz munoz romero alonso torres ramos gil serrano blanco "
                "molina ortega rubio marin sanz iglesias medina garrido cortes castillo santos guerrero lozano cano prieto "
                "cruz calvo gallego vidal leon herrera pena flores cabrera campos vega fuentes carrasco reyes caballero "
                "nieto aguilar pascual santana lorenzo montero ibanez jimenez bravo arroyo pineda cedenilla moraleda".split())


GENERICAS = set("talavera de la reina sl slu sa cb el los las del y e en bar cafeteria cafe restaurante farmacia ldo lda "
                "peluqueria tienda tiendas supermercado supermercados espana panaderia pasteleria clinica dental optica "
                "taller talleres centro toledo cerveceria estacion servicio".split())


def nucleo(nombre: str | None) -> str:
    """El nombre sin las palabras que llevan todos: «Bar La Plaza de Talavera» → «plaza»."""
    if c := locales.cadena(nombre):
        return c[0]
    limpio = [p for p in sin_tildes((nombre or "").split("|")[0]).split() if p not in GENERICAS]
    return " ".join(limpio) or sin_tildes(nombre)


def mismo_nombre(a: str, b: str) -> bool:
    a, b = nucleo(a), nucleo(b)
    if not a or not b:
        return False
    corto, largo = sorted((a, b), key=len)
    return (a == b or difflib.SequenceMatcher(None, a, b).ratio() > 0.82
            or (len(corto) > 3 and set(corto.split()) <= set(largo.split())))


def etiqueta(categoria: str | None, nombre: str) -> str | None:
    for patron, e in MANDA_NOMBRE:
        if re.search(patron, (nombre or "").lower()):
            return e
    if (c := locales.cadena(nombre)) and c[1]:
        return ("amenity:" if c[1] == "fast_food" else "shop:") + c[1]
    if categoria in DE_TAXONOMIA:
        return DE_TAXONOMIA[categoria]
    if categoria and categoria.endswith("_restaurant"):
        return "amenity:fast_food" if categoria.startswith(("pizza", "kebab")) else "amenity:restaurant"
    if categoria in VAGAS:
        for patron, e in POR_NOMBRE:
            if re.search(patron, (nombre or "").lower()):
                return e
    return None


def ediciones() -> list[str]:
    xml = urllib.request.urlopen(CUBO + "?list-type=2&prefix=release/&delimiter=/", timeout=60).read().decode()
    return sorted(set(re.findall(r"release/(\d{4}-\d\d-\d\d\.\d+)/", xml)))


def baja(edicion: str) -> list[dict]:
    import duckdb
    xml = urllib.request.urlopen(f"{CUBO}?list-type=2&prefix=release/{edicion}/theme=places/type=place/",
                                 timeout=60).read().decode()
    ficheros = [CUBO + k for k in re.findall(r"<Key>([^<]+\.parquet)</Key>", xml)]
    c = duckdb.connect()
    c.execute("INSTALL httpfs; LOAD httpfs")
    filas = c.execute(f"""
        SELECT id, names.primary, taxonomy.primary, confidence, addresses[1].freeform, phones[1], operating_status,
               [s.dataset for s in sources], (bbox.xmin + bbox.xmax) / 2, (bbox.ymin + bbox.ymax) / 2
        FROM read_parquet({ficheros})
        WHERE bbox.xmin > {CAJA[0]} AND bbox.xmax < {CAJA[1]} AND bbox.ymin > {CAJA[2]} AND bbox.ymax < {CAJA[3]}
    """).fetchall()
    proj = Projection(*eco.CENTER)
    salida = []
    for i, n, cat, conf, dire, tel, est, fuentes, lon, lat in filas:
        x, y = proj.to_xy(lat, lon)
        if n and math.hypot(x, y) < eco.URBAN_RADIUS_M:
            salida.append({"id": i, "n": n.strip(), "cat": cat, "conf": conf, "dir": dire, "tel": re.sub(r"\D", "", tel or "")[-9:],
                           "cerrado": est == "permanently_closed", "x": x, "y": y,
                           "registro": set(fuentes) <= {"BrightQuery", "Overture"}})
    return salida


# ------------------------------------------------------------ colocar en su calle
VIAS = (r"^(calle|cl|c|avenida|avda|avd|ave|av|plaza|pza|plza|pl|paseo|pso|ps|ronda|rda|carretera|ctra|cr|travesia|trva|"
        r"callejon|camino|cm|cuesta|glorieta|corredera)\b")


GENERICO = {"clothes": "Tienda de ropa", "convenience": "Alimentación", "hairdresser": "Peluquería", "beauty": "Estética",
            "restaurant": "Restaurante", "bar": "Bar", "dentist": "Dentista", "clinic": "Clínica", "car_repair": "Taller",
            "estate_agent": "Inmobiliaria", "furniture": "Muebles", "hardware": "Ferretería", "florist": "Floristería"}


def via(texto: str | None) -> str:
    base = re.split(r",|\d|\bs/n\b", texto or "", maxsplit=1)[0]
    palabras = re.sub(VIAS, "", sin_tildes(base)).split()
    return " ".join(p for p in palabras if p not in ("de", "la", "las", "los", "del", "el", "doctor", "dr"))


class Calles:
    def __init__(self, data: dict):
        self.puntos = collections.defaultdict(list)
        for s in data["seg"]:
            if s[4] >= 0:
                self.puntos[via(data["names"][s[4]])].append(((s[0] + s[2]) / 2, (s[1] + s[3]) / 2))

    def coloca(self, l: dict) -> str:
        """«bien», «movido» a su calle o «dudoso» si está lejos de la calle que dice su dirección."""
        for patron, sitio in LUGARES:
            if re.search(patron, f"{l['dir'] or ''}".lower()):
                if math.dist(sitio, (l["x"], l["y"])) < 250:
                    return "bien"
                l["x"], l["y"] = sitio
                return "movido"
        pts = self.puntos.get(via(l["dir"]))
        if not pts:
            return "sin calle"
        cerca = min(pts, key=lambda p: math.dist(p, (l["x"], l["y"])))
        d = math.dist(cerca, (l["x"], l["y"]))
        if d <= 100:
            return "bien"
        if d <= 600:
            l["x"], l["y"] = cerca
            return "movido"
        return "dudoso"


def depura(crudos: list[dict], data: dict) -> tuple[list[dict], list[dict], collections.Counter]:
    """Locales útiles, sin repetir y en su calle; los cerrados, aparte."""
    calles, cuenta = Calles(data), collections.Counter()
    juntos = collections.Counter((round(l["x"]), round(l["y"])) for l in crudos)
    abiertos, cerrados = [], []
    for l in sorted(crudos, key=lambda l: (-l["conf"] - ("alfares" in (l["dir"] or "").lower()), l["id"])):
        l["t"] = etiqueta(l["cat"], l["n"])
        if not l["t"]:
            cuenta["otra cosa"] += 1
        elif l["registro"]:
            cuenta["solo registro de empresas"] += 1
        elif not l["cerrado"] and l["conf"] < (CONFIANZA_CADENA if locales.cadena(l["n"]) else CONFIANZA):
            cuenta["poca confianza"] += 1
        else:
            sitio = calles.coloca(l)
            # muchos en el mismo punto exacto: es el centro de la ciudad por defecto, no su puerta
            if sitio == "dudoso" or (sitio == "sin calle" and juntos[round(l["x"]), round(l["y"])] >= 5):
                cuenta["mal situado"] += 1
                continue
            cuenta["movidos a su calle"] += sitio == "movido"
            lista = cerrados if l["cerrado"] else abiertos
            if any(repetido(l, o) for o in lista):
                cuenta["repetido"] += 1
            else:
                lista.append(l)
    return abiertos, cerrados, cuenta


def repetido(a: dict, b: dict) -> bool:
    d = math.dist((a["x"], a["y"]), (b["x"], b["y"]))
    ca, cb = locales.cadena(a["n"]), locales.cadena(b["n"])
    if ca and cb and ca[0] == cb[0] and ca[0] in locales.UNICAS and a["t"] == b["t"]:
        return True
    if a["t"] == b["t"] == "amenity:fuel":
        return d < 120
    if a["tel"] and a["tel"] == b["tel"] and len(a["tel"]) == 9 and d < CERCA:
        return True
    return d < alcance(a["n"]) and mismo_nombre(a["n"], b["n"])


def alcance(nombre: str) -> float:
    """Dos fichas de la misma cadena a menos de 350 m son la misma tienda mal situada."""
    return 350.0 if locales.cadena(nombre) else CERCA


def ya_en_osm(l: dict, osm_biz: list[dict]) -> dict | None:
    for b in osm_biz:
        d = math.dist((l["x"], l["y"]), (b["x"], b["y"]))
        if d < alcance(l["n"]) and mismo_nombre(l["n"], b["n"]):
            return b
        if d < MUY_CERCA and l["t"] == "amenity:fuel" and b["t"] == "fuel":
            return b
    return None


def main(edicion: str | None = None) -> None:
    edicion = edicion or ediciones()[-1]
    with open("docs/data.json", encoding="utf-8") as fh:
        data = json.load(fh)
    del_mapa = [b for b in data["biz"] if not b["id"].startswith("v")]
    antes = None
    if os.path.exists(SALIDA):
        with open(SALIDA, encoding="utf-8") as fh:
            antes = json.load(fh)
        del_mapa += [b for b in antes["osm_cerrados"] if b["id"] not in {o["id"] for o in del_mapa}]
    crudos = baja(edicion)
    abiertos, cerrados, cuenta = depura(crudos, data)
    nuevos, en_mapa = [], 0
    for l in abiertos:
        if ya_en_osm(l, del_mapa):
            en_mapa += 1
        else:
            nuevos.append(l)
    # un local del mapa que Overture da por cerrado, y que no sigue abierto con otra ficha
    osm_cerrados = []
    for l in cerrados:
        b = ya_en_osm(l, del_mapa)
        if b and b["k"] and not any(math.dist((o["x"], o["y"]), (b["x"], b["y"])) < CERCA and mismo_nombre(o["n"], b["n"])
                                    for o in abiertos):
            osm_cerrados.append({k: b[k] for k in ("id", "n", "x", "y", "t", "k", "s")})
    cuenta.update({"en el catálogo": len(crudos), "ya en el mapa": en_mapa, "nuevos": len(nuevos), "cerrados": len(cerrados)})

    def ficha(l: dict) -> dict:
        kind, valor = l["t"].split(":")
        nombre = SIN_NOMBRE.get(valor) or (GENERICO.get(valor, "Local") if es_persona(l["n"]) else l["n"].split(" | ")[0])
        return {"id": "v" + l["id"][:12], "n": nombre[:60], "o": kind, "t": valor, "c": osm.classify({kind: valor})[0],
                "x": round(l["x"], 1), "y": round(l["y"], 1), "d": (l["dir"] or "")[:60]}
    salida = {"edicion": edicion, "cuenta": dict(sorted(cuenta.items())),
              "nuevos": [ficha(l) for l in sorted(nuevos, key=lambda l: l["id"])],
              "cerrados": [ficha(l) for l in sorted(cerrados, key=lambda l: l["id"])],
              "osm_cerrados": sorted(osm_cerrados, key=lambda b: b["id"]),
              }
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=0, separators=(",", ":"))
    print(edicion, dict(cuenta))
    print("cerrados que el mapa tenía abiertos:", [b["n"] for b in osm_cerrados])


if __name__ == "__main__":
    main(*sys.argv[1:])
