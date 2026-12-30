"""Descarga del INE las estadísticas reales del simulador y las deja en datos/estadisticas.json.

Uso:  python3 scripts/estadisticas_ine.py
La primera vez baja unos 400 MB a raw/ine/ (git los ignora); después reutiliza lo bajado.
Para actualizar un año, basta con borrar raw/ine/ y volver a lanzarlo.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
import statistics
import urllib.request

API = "https://servicios.ine.es/wstempus/js/ES/"
CACHE = "raw/ine"
SALIDA = "datos/estadisticas.json"
CLM = "Castilla - La Mancha"

COM = "Comercio al por menor de "
ESP = " en establecimientos especializados"
ALIM = COM + "productos alimenticios, bebidas y tabaco" + ESP
OTROS = COM + "otros artículos" + ESP
HOGAR = COM + "otros artículos de uso doméstico" + ESP
CULT = COM + "artículos culturales y recreativos" + ESP
NOESP = "Comercio al por menor en establecimientos no especializados"
BEB, REST = "Establecimientos de bebidas", "Restaurantes y puestos de comidas"

#: Con qué actividad del INE se compara cada tipo del catálogo:
#: (actividad a 4 dígitos, grupo a 3 dígitos, división en la tabla regional, división CNAE).
ACTIVIDAD = {
    "cafeteria": (BEB, BEB, "Servicios de comidas y bebidas", 56),
    "copas": (BEB, BEB, "Servicios de comidas y bebidas", 56),
    "restaurante": (REST, REST, "Servicios de comidas y bebidas", 56),
    "heladeria": (REST, REST, "Servicios de comidas y bebidas", 56),
    "panaderia": (COM + "pan y productos de panadería, confitería y pastelería" + ESP, ALIM, ALIM, 47),
    "gourmet": ("Otro comercio al por menor de productos alimenticios" + ESP, ALIM, ALIM, 47),
    "super_proximidad": (NOESP + ", con predominio en productos alimenticios, bebidas y tabaco", NOESP, NOESP, 47),
    "farmacia": (COM + "productos farmacéuticos" + ESP, OTROS, OTROS, 47),
    "moda": (COM + "prendas de vestir" + ESP, OTROS, OTROS, 47),
    "floristeria": (COM + "flores, plantas, semillas, fertilizantes, animales de compañía y alimentos para "
                    "los mismos" + ESP, OTROS, OTROS, 47),
    "ceramica": ("Otro comercio al por menor de artículos nuevos" + ESP, OTROS, OTROS, 47),
    "optica": ("Otro comercio al por menor de artículos nuevos" + ESP, OTROS, OTROS, 47),
    "custom": ("Otro comercio al por menor de artículos nuevos" + ESP, OTROS, OTROS, 47),
    "ferreteria": (COM + "ferretería, pintura y vidrio" + ESP, HOGAR, HOGAR, 47),
    "libreria": (COM + "periódicos y artículos de papelería" + ESP, CULT, CULT, 47),
    "peluqueria": ("Peluquería y otros tratamientos de belleza", "Otros servicios personales",
                   "Otros servicios personales", 96),
    "gimnasio": ("Actividades de los gimnasios", "Actividades deportivas",
                 "Actividades deportivas, recreativas y de entretenimiento", 93),
    "dental": ("Actividades odontológicas", "Actividades médicas y odontológicas", "Actividades sanitarias", 86),
    "mascotas": ("Actividades veterinarias", "Actividades veterinarias", "Actividades veterinarias", 75),
    "academia": ("Otra educación n.c.o.p", "Otra educación", "Educación", 85),
    "consultoria": ("Otras actividades de consultoría de gestión empresarial",
                    "Actividades de consultoría de gestión empresarial",
                    "Actividades de las sedes centrales; actividades de consultoría de gestión empresarial", 70),
    "coworking": ("Actividades administrativas y auxiliares de oficina",
                  "Actividades administrativas y auxiliares de oficina",
                  "Actividades administrativas de oficina y otras actividades auxiliares a las empresas", 82),
    "taller": ("Mantenimiento y reparación de vehículos de motor",) * 3 + (45,),
}

#: Actividad y división regional de los locales que ya existen (clave: sector en talavera_sim/sectores.py).
LOCALES = {
    "bar": (BEB, "Servicios de comidas y bebidas"), "restaurante": (REST, "Servicios de comidas y bebidas"),
    "supermercado": (ACTIVIDAD["super_proximidad"][0], NOESP),
    "fruteria": (COM + "frutas y hortalizas" + ESP, ALIM), "carniceria": (COM + "carne y productos cárnicos" + ESP, ALIM),
    "panaderia": (ACTIVIDAD["panaderia"][0], ALIM), "alimentacion": (ACTIVIDAD["gourmet"][0], ALIM),
    "bebidas": (COM + "bebidas" + ESP, ALIM), "estanco": (COM + "productos de tabaco" + ESP, ALIM),
    "bazar": ("Otro comercio al por menor en establecimientos no especializados", NOESP),
    "ropa": (ACTIVIDAD["moda"][0], OTROS), "calzado": (COM + "calzado y artículos de cuero" + ESP, OTROS),
    "joyeria": (COM + "artículos de relojería y joyería" + ESP, OTROS),
    "cosmetica": (COM + "productos cosméticos e higiénicos" + ESP, OTROS),
    "farmacia": (ACTIVIDAD["farmacia"][0], OTROS), "ortopedia": (COM + "artículos médicos y ortopédicos" + ESP, OTROS),
    "flores_mascotas": (ACTIVIDAD["floristeria"][0], OTROS), "otro_comercio": (ACTIVIDAD["optica"][0], OTROS),
    "segunda_mano": (COM + "artículos de segunda mano en establecimientos", OTROS),
    "textil_hogar": (COM + "textiles" + ESP, HOGAR), "ferreteria": (ACTIVIDAD["ferreteria"][0], HOGAR),
    "muebles": (COM + "muebles, aparatos de iluminación y otros artículos de uso doméstico" + ESP, HOGAR),
    "electrodomesticos": (COM + "aparatos electrodomésticos" + ESP, HOGAR),
    "informatica": (COM + "ordenadores, equipos periféricos y programas informáticos" + ESP,
                    COM + "equipos para las tecnologías de la información y las comunicaciones" + ESP),
    "telefonia": (COM + "equipos de telecomunicaciones" + ESP,
                  COM + "equipos para las tecnologías de la información y las comunicaciones" + ESP),
    "libreria": (COM + "libros" + ESP, CULT), "papeleria": (ACTIVIDAD["libreria"][0], CULT),
    "deportes": (COM + "artículos deportivos" + ESP, CULT), "juguetes": (COM + "juegos y juguetes" + ESP, CULT),
    "gasolinera": (COM + "combustible para la automoción" + ESP, COM + "combustible para la automoción" + ESP),
    "taller": ("Mantenimiento y reparación de vehículos de motor",) * 2,
    "concesionario": ("Venta de vehículos de motor",) * 2,
    "recambios": (COM + "repuestos y accesorios de vehículos de motor",
                  "Comercio de repuestos y accesorios de vehículos de motor"),
    "motos": ("Venta, mantenimiento y reparación de motocicletas y de sus repuestos y accesorios",) * 2,
    "peluqueria": (ACTIVIDAD["peluqueria"][0], "Otros servicios personales"),
    "tintoreria": ("Lavado y limpieza de prendas textiles y de piel", "Otros servicios personales"),
    "reparacion": ("Reparación de ordenadores, efectos personales y artículos de uso doméstico",) * 2,
    "dentista": (ACTIVIDAD["dental"][0], "Actividades sanitarias"),
    "medico": ("Actividades de medicina especializada", "Actividades sanitarias"),
    "sanitario": ("Otras actividades sanitarias", "Actividades sanitarias"),
    "veterinario": ("Actividades veterinarias",) * 2,
    "gimnasio": (ACTIVIDAD["gimnasio"][0], "Actividades deportivas, recreativas y de entretenimiento"),
    "academia": (ACTIVIDAD["academia"][0], "Educación"),
    "inmobiliaria": ("Actividades inmobiliarias por cuenta de terceros", "Actividades inmobiliarias"),
    "viajes": ("Actividades de las agencias de viajes", "Actividades de agencias de viajes, operadores turísticos, "
               "servicios de reservas y actividades relacionadas con los mismos"),
    "consultoria": (ACTIVIDAD["consultoria"][0], ACTIVIDAD["consultoria"][2]),
    "alojamiento": ("Servicios de alojamiento",) * 2,
}

#: Gasto de los hogares en lo que vende cada negocio (códigos a 5 dígitos de la EPF).
GASTO = {
    "cafeteria": ["Consumiciones en bares y cafeterías"],
    "copas": ["Consumiciones en pubs y discotecas"],
    "restaurante": ["Menú del día en bares y restaurantes", "Comidas y cenas en restaurantes",
                    "Servicios de comida rápida y comida para llevar"],
    "heladeria": ["Helados y hielo"],
    "panaderia": ["Pan", "Otros productos de panadería"],
    "gourmet": ["Queso y requesón de origen animal y no animal", "Charcutería y carne seca, salada o ahumada",
                "Vinos de uva", "Aceite de oliva", "Confitura, mermelada y miel", "Espirituosos y licores"],
    "super_proximidad": ["*Productos alimenticios", "*Bebidas no alcohólicas"],
    "farmacia": ["Productos farmacéuticos", "Hierbas medicinales y productos homeopáticos",
                 "Otros productos sanitarios para uso personal"],
    "moda": ["Prendas de vestir para hombre*", "Prendas de vestir para mujer*", "Prendas de vestir para niños*",
             "Prendas de vestir para niñas*", "Prendas de vestir para bebés*",
             "Complementos y accesorios de prendas de vestir"],
    "floristeria": ["Plantas y flores", "Productos de jardinería"],
    "ceramica": ["Cristalería, vajilla, vidrio, cerámica y porcelana"],
    "optica": ["Gafas graduadas y otros artículos de apoyo a la visión"],
    "ferreteria": ["Accesorios de ferretería", "Herramientas eléctricas y accesorios",
                   "Herramientas y accesorios no eléctricos",
                   "Materiales para el mantenimiento y reparaciones corrientes de la vivienda"],
    "libreria": ["Libros educativos y de texto", "Otros libros", "Periódicos", "Revistas",
                 "Artículos de papelería y pintura"],
    "peluqueria": ["Peluquería", "Tratamientos de estética personal"],
    "gimnasio": ["Participación en eventos deportivos"],
    "dental": ["Servicios dentales ambulatorios"],
    "mascotas": ["Servicios veterinarios y otro tipo de servicios para mascotas", "Artículos relativos a mascotas"],
    "academia": ["Enseñanzas no relacionadas con el sistema educativo"],
    "taller": ["Mantenimiento y reparaciones de vehículos personales en talleres"],
}

#: Grupo de gasto (2 dígitos) del que sale la elasticidad a la renta de cada negocio.
GRUPO = {
    "cafeteria": "Restaurantes y servicios de alojamiento", "copas": "Restaurantes y servicios de alojamiento",
    "restaurante": "Restaurantes y servicios de alojamiento", "heladeria": "Restaurantes y servicios de alojamiento",
    "panaderia": "Alimentos y bebidas no alcohólicas", "gourmet": "Alimentos y bebidas no alcohólicas",
    "super_proximidad": "Alimentos y bebidas no alcohólicas", "farmacia": "Sanidad", "optica": "Sanidad",
    "dental": "Sanidad", "moda": "Vestido y calzado", "academia": "Servicios de educación",
    "peluqueria": "Cuidado personal, protección social, y bienes y servicios diversos",
}
GRUPO_DEFECTO = "Actividades recreativas, deporte y cultura"
GRUPO_HOGAR = "Muebles, artículos del hogar y artículos para el mantenimiento corriente del hogar"

#: Serie mensual de ventas que da la estacionalidad (ICM para comercio, IASS para servicios).
ICM = {"alimentacion": "productos alimenticios, bebidas y tabaco" + ESP, "super": NOESP + ", con predominio",
       "hogar": "otros artículos de uso doméstico", "cultura": "artículos culturales y recreativos",
       "otros": "otros artículos en establecimientos", "comercio": "excepto de vehículos de motor"}
IASS = {"hosteleria": "Servicios de comidas y bebidas", "profesional": "Actividades profesionales, científicas",
        "consultoria": "Actividades de consultoría de gestión", "oficina": "Actividades administrativas de oficina"}


# ---------------------------------------------------------------- descarga
def baja(url: str) -> bytes:
    os.makedirs(CACHE, exist_ok=True)
    ruta = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest())
    if not os.path.exists(ruta):
        with urllib.request.urlopen(url, timeout=300) as r, open(ruta, "wb") as fh:
            fh.write(r.read())
    with open(ruta, "rb") as fh:
        return fh.read()


def series(tabla: int, ultimos: int = 1) -> list[tuple[str, list[dict]]]:
    datos = json.loads(baja(f"{API}DATOS_TABLA/{tabla}?nult={ultimos}&tip=AM"))
    return [(re.sub(r"\s+", " ", s["Nombre"]).strip(), s.get("Data", [])) for s in datos]


def pivota(tabla: int, prefijo: str = "Total Nacional") -> dict[str, dict[str, float]]:
    """{actividad: {variable: valor}} de una tabla «prefijo. Variable. Actividad[. Tamaño]»."""
    out: dict[str, dict[str, float]] = {}
    for nombre, datos in series(tabla):
        if not nombre.startswith(prefijo) or not datos or datos[0]["Valor"] is None:
            continue
        partes = [p.strip() for p in nombre.replace("Dato base.", "").rstrip(". ").split(". ")]
        # las tablas por comunidad añaden al final una nota metodológica
        clave = partes[2] if prefijo == CLM else ". ".join(partes[2:])
        out.setdefault(clave, {})[partes[1]] = datos[0]["Valor"]
    return out


# ---------------------------------------------------------------- cálculo
def sectores() -> dict:
    """La cuenta real de cada sector: ventas por persona, compras, personal y tamaño."""
    nac = {**pivota(36194), **pivota(36179)}
    explot = {**pivota(36199), **pivota(36184)}
    talla = {**pivota(36195), **pivota(36180)}
    ext = {**pivota(36202), **pivota(36187)}
    clm = {**pivota(36203, CLM), **pivota(36188, CLM)}
    salarial = {}
    for nombre, datos in series(6033, 12):
        if "Coste laboral total" in nombre:
            v = {(d["Anyo"], d["T3_Periodo"]): d["Valor"] for d in datos}
            t = ("T1", "T2", "T3")
            if all(v.get((a, q)) for a in (2024, 2026) for q in t):
                salarial[nombre.split(".")[0]] = sum(v[2026, q] for q in t) / sum(v[2024, q] for q in t)
    division = {45: "Venta y reparación de vehículos de motor y motocicletas",
                47: "Comercio al por menor, excepto de vehículos de motor y motocicletas",
                56: "Servicios de comidas y bebidas", 96: "Otros servicios personales", 85: "Educación",
                93: "Actividades deportivas, recreativas y de entretenimiento", 86: "Actividades sanitarias",
                75: "Actividades veterinarias", 82: "Actividades administrativas de oficina y otras actividades "
                "auxiliares a las empresas", 70: "Actividades de las sedes centrales; actividades de consultoría "
                "de gestión empresarial"}
    out = {}
    for tipo, (a4, a3, reg, div) in ACTIVIDAD.items():
        n4, n3, g, c = nac[a4], nac[a3], nac[reg], clm[reg]
        m = talla[a3 + ". De 2 a 9"]
        prod = lambda d: d["Cifra de negocios"] * 1000 / d["Personal ocupado"]  # noqa: E731
        compras = lambda d: d["Total de compras de bienes y servicios"] / d["Cifra de negocios"]  # noqa: E731
        e = explot[a3]
        exteriores = e["Gastos en servicios exteriores"] / e["Cifra de negocios"]
        x = ext[division[div]]
        remun = m["Personal remunerado"]
        # el INE cuenta personas; aquí se pasa a jornadas completas, que es como se contrata
        jornada = n4["Personal remunerado equivalente a tiempo completo"] / n4["Personal remunerado"]
        asalariados = remun / m["Personal ocupado"]
        # lo que se paga en la región frente a España en ese grupo de actividad
        sueldo = lambda d, o: d["Sueldos y salarios"] / o["Personal ocupado"]  # noqa: E731
        region = min(1.0, sueldo(c, c) / sueldo(explot[reg], g)) if reg in explot else 1.0
        por_ocupado = prod(m) * prod(n4) / prod(n3) * prod(c) / prod(g)
        out[tipo] = {
            "actividad": a4, "grupo": a3, "division": div,
            "empresas_es": round(n4["Número de empresas"]),
            "cifra_es_meur": round(n4["Cifra de negocios"] / 1000),
            "ocupados_es": round(n4["Personal ocupado"]),
            "ventas_empresa_es": round(n4["Cifra de negocios"] * 1000 / n4["Número de empresas"]),
            "ventas_ocupado_es": round(prod(n4)),
            # microempresa del grupo, llevada a la actividad concreta y a Castilla-La Mancha
            "ventas_jornada": round(por_ocupado / (asalariados * jornada + 1 - asalariados)),
            "ventas_local_clm": round(c["Cifra de negocios"] * 1000 / c["Número de locales"]
                                      * (n4["Cifra de negocios"] / n4["Número de empresas"])
                                      / (g["Cifra de negocios"] / g["Número de empresas"])),
            "ocupados_local_clm": round(c["Personal ocupado"] / c["Número de locales"]
                                        * (n4["Personal ocupado"] / n4["Número de empresas"])
                                        / (g["Personal ocupado"] / g["Número de empresas"]), 2),
            "locales_clm": round(c["Número de locales"] * n4["Número de empresas"] / g["Número de empresas"]),
            "compras_pct": round(compras(m) + compras(n4) - compras(n3) - exteriores, 4),
            "exteriores_pct": round(exteriores, 4),
            "alquiler_pct_exteriores": round(x["Arrendamientos y cánones"] / x["Gastos en servicios exteriores"], 3),
            "coste_jornada_2024": round(m["Gastos de personal"] * 1000 / remun / jornada * region),
            "sueldo_clm_sobre_es": round(region, 3),
            "jornada_media": round(jornada, 3), "asalariados_pct": round(asalariados, 3),
            "excedente_pct": round(n4["Excedente bruto de explotación"] / n4["Cifra de negocios"], 3),
            "excedente_micro_pct": round(m["Excedente bruto de explotación"] / m["Cifra de negocios"], 3),
            "subida_salarial": round(next((v for k, v in salarial.items() if k == division[div].split(";")[0]),
                                          statistics.median(salarial.values())), 4),
        }
    return out


def ventas_por_local() -> dict:
    """Locales y ventas medias por local en Castilla-La Mancha de cada actividad de LOCALES (euros de 2024)."""
    nac = {**pivota(36194), **pivota(36179)}
    clm = {**pivota(36203, CLM), **pivota(36188, CLM)}
    media = lambda d, k: d["Cifra de negocios"] * 1000 / d[k]  # noqa: E731
    out = {}
    for clave, (a4, reg) in LOCALES.items():
        peso = nac[a4]["Número de empresas"] / nac[reg]["Número de empresas"]
        out[clave] = {"actividad": a4, "locales_clm": round(clm[reg]["Número de locales"] * peso),
                      "ventas": round(media(clm[reg], "Número de locales") * media(nac[a4], "Número de empresas")
                                      / media(nac[reg], "Número de empresas")),
                      "ocupados": round(clm[reg]["Personal ocupado"] / clm[reg]["Número de locales"]
                                        * nac[a4]["Personal ocupado"] / nac[a4]["Número de empresas"]
                                        / (nac[reg]["Personal ocupado"] / nac[reg]["Número de empresas"]), 2)}
    return out


def gasto() -> dict:
    nac = {}
    for nombre, datos in series(73781):
        if ". Gasto monetario. Gasto medio por persona. Precios corrientes" in nombre and datos and datos[0]["Valor"]:
            nac[nombre.split(". Gasto monetario")[0]] = datos[0]["Valor"]
    grupos_es, grupos_clm = {}, {}
    for nombre, datos in series(73992):
        m = re.match(r"(Total Nacional|Castilla - La Mancha)\. (.+?)\. Dato base\. Gasto medio por persona", nombre)
        if m and datos and datos[0]["Valor"]:
            (grupos_es if m[1] == "Total Nacional" else grupos_clm)[m[2]] = datos[0]["Valor"]
    quintil: dict[str, dict[str, float]] = {}
    for nombre, datos in series(73828):
        m = re.match(r"Gasto medio por persona\. Quintil (\d)\. (.+?)\. Dato base", nombre)
        if m and datos and datos[0]["Valor"]:
            quintil.setdefault(m[2], {})[m[1]] = datos[0]["Valor"]
    total = quintil["Índice general"]
    salto = math.log(total["5"] / total["1"])
    elast = {g: round(math.log(q["5"] / q["1"]) / salto, 2) for g, q in quintil.items()
             if q.get("1") and q.get("5")}
    por_tipo = {}
    for tipo, items in GASTO.items():
        partidas = {}
        for it in items:
            if it.startswith("*"):
                partidas[it[1:]] = next(v for k, v in grupos_es.items() if k == it[1:])
            elif it.endswith("*"):
                k = next(k for k in nac if k.startswith(it[:-1]))
                partidas[it[:-1]] = nac[k]
            else:
                partidas[it] = nac[it]
        por_tipo[tipo] = {"eur_persona": round(sum(partidas.values()), 1),
                          "partidas": {k: round(v, 1) for k, v in partidas.items()}}
    return {"por_tipo": por_tipo, "elasticidad": elast,
            "total_es": nac.get("Total") or None,
            "grupos_clm": grupos_clm, "grupos_es": grupos_es,
            "clm_sobre_es": round(grupos_clm["Total"] / grupos_es["Total"], 3)}


def estacionalidad() -> dict:
    """Media de los índices mensuales de 2023, 2024 y 2025 sobre la media de cada año."""
    def media(datos):
        meses: dict[int, dict[int, float]] = {}
        for d in datos:
            if d["Anyo"] in (2023, 2024, 2025):
                meses.setdefault(d["Anyo"], {})[int(d["T3_Periodo"][1:])] = d["Valor"]
        anos = [m for m in meses.values() if len(m) == 12]
        return [statistics.mean(a[i] / statistics.mean(a.values()) for a in anos) for i in range(1, 13)]

    # cuánto se aparta Castilla-La Mancha del conjunto de España cada mes
    region = {}
    for clave, tabla in (("comercio", 60110), ("servicios", 60294)):
        pares = {}
        for nombre, datos in series(tabla, 48):
            if "Índice" in nombre and "ariaci" not in nombre and "sin " not in nombre.lower():
                zona = "clm" if CLM in nombre else "es" if "Nacional" in nombre else None
                if zona and zona not in pares and datos:
                    pares[zona] = media(datos)
        region[clave] = [round(a / b, 3) for a, b in zip(pares["clm"], pares["es"])]
    out = {"region": region}
    for tabla, mapa, cond in ((60094, ICM, "Índice."), (60288, IASS, "Nacional. Índice")):
        for nombre, datos in series(tabla, 48):
            if cond not in nombre or "General" not in nombre and tabla == 60094:
                continue
            for clave, texto in mapa.items():
                if texto not in nombre or clave in out:
                    continue
                out[clave] = [round(v, 3) for v in media(datos)]
    return out


def supervivencia() -> dict:
    out = {}
    txt = baja("https://www.ine.es/jaxi/files/tpx/es/csv_bdsc/82469.csv?nocab=1").decode("utf-8-sig")
    tabla: dict[str, dict[str, float]] = {}
    for act, ano, valor in list(csv.reader(io.StringIO(txt), delimiter=";"))[1:]:
        if valor.strip():
            tabla.setdefault(act, {})[ano[-4:]] = float(valor.replace(".", "").replace(",", "."))
    for act, v in tabla.items():
        clave = "total" if act == "Todas las actividades" else act[:2]
        if (clave == "total" or clave.isdigit()) and v.get("2019", 0) > 100:
            out[clave] = [round(v[str(a)] / v["2019"], 3) for a in range(2020, 2025) if str(a) in v]
    return out


def precios() -> dict:
    datos = next(d for n, d in series(76125, 40) if n.startswith("Nacional. Índice general. Índice"))
    v = {(d["Anyo"], d["T3_Periodo"]): d["Valor"] for d in datos}
    media = lambda a: statistics.mean(x for (y, _), x in v.items() if y == a)  # noqa: E731
    ultimo = max(v)
    return {"ultimo_mes": f"{ultimo[0]}-{ultimo[1][1:]}",
            "de_2024": round(v[ultimo] / media(2024), 4), "de_2025": round(v[ultimo] / media(2025), 4)}


def salarios() -> dict:
    out = {}
    for nombre, datos in series(28191):
        m = re.match(r"Ambos sexos\. (Total Nacional|Castilla - La Mancha)\. Dato base\. (Mediana|Media)", nombre)
        if m and datos:
            out[("es" if "Nacional" in m[1] else "clm") + "_" + m[2].lower()] = round(datos[0]["Valor"])
    return {"ano": 2024, **out}


def municipio() -> dict:
    ramas, clm_ramas = {}, {}
    for nombre, datos in series(82329):
        if "Talavera de la Reina" in nombre and datos:
            ramas[nombre.split(". ")[0].replace("Talavera de la Reina", "Total")] = round(datos[0]["Valor"])
    comercio = 0.0
    for nombre, datos in series(82308):
        m = re.match(r"Castilla - La Mancha\. Total\. Total\. (.+?)\. Empresas", nombre)
        if m and datos:
            clm_ramas[m[1]] = datos[0]["Valor"]
    for k in ("Comercio al por mayor", "Comercio al por menor", "Transporte terrestre y por tubería",
              "Almacenamiento, depósito y actividades anexas al transporte", "Actividades postales y de mensajería",
              "Servicios de alojamiento", "Servicios de comidas y bebidas"):
        comercio += clm_ramas.get(k, 0.0)
    return {"empresas": ramas, "clm_comercio_transporte_hosteleria": round(comercio),
            "clm_partes": {k: v for k, v in clm_ramas.items() if k.startswith(("Comercio al por", "Transporte",
                           "Almacen", "Actividades postales", "Servicios de alojamiento", "Servicios de comidas"))}}


#: Lo que Indicadores Urbanos publica de Talavera: tabla y comienzo del nombre de cada serie.
URBANOS = {
    69302: {"hogares": "Número total de hogares", "viviendas_vacias_pct": "Proporción de viviendas vacías",
            "vivienda_eur_m2": "Precio medio por metro cuadrado de la vivienda (Euros/m2)"},
    69303: {"paro_pct": "Tasa de desempleo", "actividad_pct": "Tasa de actividad",
            "empleo_servicios_pct": "Proporción de empleo en servicios"},
    69306: {"trabajo_a_pie_pct": "Porcentaje de desplazamientos al trabajo a pie",
            "trabajo_coche_pct": "Porcentaje de desplazamientos al trabajo en coche",
            "trabajo_bus_pct": "Porcentaje de desplazamientos al trabajo en transporte público"},
    69307: {"pernoctaciones": "Número de pernoctaciones turísticas anuales",
            "plazas_turisticas": "Número de plazas disponibles en establecimientos turísticos"},
    69301: {"menores_15_pct": "Proporción de población de  0-14 años",
            "mayores_65_pct": "Proporción de población >=65 años", "edad_mediana": "Edad mediana"},
}


def urbanos() -> dict:
    out = {}
    for tabla, campos in URBANOS.items():
        for nombre, datos in series(tabla, 6):
            if not nombre.startswith("Talavera de la Reina. ") or "Mujeres" in nombre or "Hombres" in nombre:
                continue
            for clave, texto in campos.items():
                ultimo = next((d for d in datos if d["Valor"] is not None), None)
                if nombre.split(". ", 1)[1].startswith(texto) and ultimo:
                    out[clave] = {"valor": ultimo["Valor"], "ano": ultimo["Anyo"]}
    return out


def main() -> None:
    datos = {
        "precios": precios(), "sectores": sectores(), "ventas_local": ventas_por_local(), "gasto": gasto(),
        "estacionalidad": estacionalidad(), "supervivencia": supervivencia(), "salarios": salarios(),
        "municipio": municipio(), "urbanos": urbanos(),
    }
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
    print(SALIDA, round(os.path.getsize(SALIDA) / 1024), "KB")


if __name__ == "__main__":
    main()
