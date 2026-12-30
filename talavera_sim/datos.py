"""Los datos reales del simulador, cada uno con su fuente.

Las estadísticas del INE vienen de ``datos/*.json`` (las descargan ``scripts/estadisticas_ine.py`` y
``scripts/territorio_ine.py``). Aquí se leen y se añaden las cifras legales y de mercado que no
publica el INE. Lo que no tiene fuente está en ``SUPUESTOS`` y se enseña como tal en la app.
"""
from __future__ import annotations

import csv
import json
import os

AQUI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")


def lee(nombre: str) -> dict:
    with open(os.path.join(AQUI, nombre + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


INE = lee("estadisticas")
SECCIONES = lee("secciones")
COMARCA = lee("comarca")
TURISMO = lee("turismo")
LOCALES = lee("locales_overture")
MOVILIDAD = lee("movilidad")
EMPRESAS = lee("borme")
ALQUILER = lee("alquiler")
#: Solo si alguien ha pasado el fichero del Catastro por ``scripts/catastro.py``.
CATASTRO = lee("catastro") if os.path.exists(os.path.join(AQUI, "catastro.json")) else None

#: Euros de 2024 (los de las encuestas) a euros de noviembre de 2026.
IPC_2024 = INE["precios"]["de_2024"]
IPC_2025 = INE["precios"]["de_2025"]

POB_CLM = SECCIONES["zonas"]["clm"]["poblacion"]
RENTA = {k: v["renta"] for k, v in SECCIONES["zonas"].items()}

# ---------------------------------------------------------------- normas
SMI_ANUAL = 18_004.0            # RD 1013/2026: 1.286 € en 14 pagas, desde el 1-1-2027
SMI_MES = SMI_ANUAL / 12
COTIZACION = 1.322              # sueldo bruto → coste para la empresa
COSTE_MINIMO_JORNADA = SMI_ANUAL * COTIZACION
MESES_FIANZA = 2                # LAU, art. 36: dos mensualidades en local de negocio
#: Cuota mensual de autónomos de 2027 por rendimiento neto mensual (tope del tramo, cuota).
CUOTA_AUTONOMO = [(670, 206.53), (900, 227.19), (1166.70, 268.50), (1300, 300.51), (1700, 303.61),
                  (1850, 361.44), (2030, 382.09), (2330, 402.75), (2760, 428.56), (3190, 454.38),
                  (3620, 480.20), (4050, 506.01), (6000, 547.32), (None, 609.28)]

TARIFA_PLANA = 89.5            # 80 € más la cotización de equidad (MEI), los 12 primeros meses

#: Ayudas para quien está en paro y se da de alta como autónomo. ``mes``: cuándo se supone que llega el dinero.
AYUDAS = [
    {"id": "cuota1", "nombre": "Cuota de autónomos del primer año", "euros": 960, "mes": 9, "quien": "Junta de Castilla-La Mancha",
     "requisito": "Apuntado en el paro el día antes del alta.", "plazo": "Del 1 de enero al 15 de julio de 2027, para altas "
     "entre el 1 de julio de 2026 y el 30 de junio de 2027.", "url": "https://www.jccm.es"},
    {"id": "inicio", "nombre": "Gastos para empezar", "euros": 3000, "mes": 9, "quien": "Junta de Castilla-La Mancha",
     "requisito": "Lo mismo que la anterior. Se pide aparte.", "plazo": "El mismo.", "url": "https://www.jccm.es"},
    {"id": "ipeta", "nombre": "Alta como autónomo en Talavera", "euros": 2000, "mes": 9, "quien": "Ayuntamiento (IPETA)",
     "requisito": "Estar en paro, tener el domicilio fiscal en Talavera y presentar un plan de empresa.",
     "plazo": "Hasta que se acabe: hay 20.000 €, o sea, diez ayudas.",
     "url": "https://talavera.es/noticias/el-ayuntamiento-abre-el-plazo-para-solicitar-las-ayudas-a-la-contratacion-y-al-autoempleo/"},
    {"id": "cuota2", "nombre": "Cuota de autónomos del segundo año", "euros": 960, "mes": 21, "quien": "Junta de Castilla-La Mancha",
     "requisito": "Llevar entre 12 y 24 meses de alta.", "plazo": "La convocatoria del segundo año.", "url": "https://www.jccm.es"},
    {"id": "consolida", "nombre": "Seguir abierto", "euros": 2000, "mes": 21, "quien": "Junta de Castilla-La Mancha",
     "requisito": "Mujeres, jóvenes o negocios en zonas rurales, con entre 12 y 36 meses de alta.",
     "plazo": "La convocatoria del segundo año.", "url": "https://www.jccm.es", "extra": True},
]

#: Empresas de comercio, transporte y hostelería por habitante, Talavera frente a Castilla-La Mancha.
POB_MUNICIPIO = 84_757
DENSIDAD = (INE["municipio"]["empresas"]["Comercio, transporte y hostelería"] / POB_MUNICIPIO
            / (INE["municipio"]["clm_comercio_transporte_hosteleria"] / POB_CLM))

#: Reparto a pie / en coche de los viajes dentro de la ciudad (PMUS de Talavera).
A_PIE = 0.4733
#: Lo que compra la comarca, en vecinos equivalentes. Es un cálculo; los móviles lo confirman: el 23% de las
#: visitas que no son por trabajo vienen de fuera, y el simulador da a la comarca y las pedanías el 21%.
TURISTAS_DIA = (TURISMO["nacionales"]["total"] + TURISMO["extranjeros"]["total"]) / 365
COMPRADORES_COMARCA = COMARCA["equivalentes"]
#: Los que salen de casa en otro municipio y vienen a Talavera a algo que no es trabajar (móviles, 2024).
VIENEN = MOVILIDAD["vienen"]
#: De ellos, los que aparcan y andan por la calle: la misma parte que entre los vecinos (supuesto).
VISITANTES = {dia: TURISTAS_DIA + n * A_PIE for dia, n in VIENEN.items()}
VISITANTES_DIA = VISITANTES["laborable"]
#: De cada 100 viajes, 45,9 son la vuelta a casa (encuesta EDM2018: el 91,8% tiene la casa en un extremo).
IDA = 1 - 0.918 / 2


def aforos() -> list[dict]:
    """Conteos de peatones hechos en la calle: ``datos/aforos.csv``, con las columnas que copia la app."""
    with open(os.path.join(AQUI, "aforos.csv"), encoding="utf-8") as fh:
        return [{"calle": f["calle"], "cuando": f["cuando"], "min": float(f["minutos"]), "n": int(f["personas"])}
                for f in csv.DictReader(fh, delimiter=";")]


def cuota_autonomo(neto_mes: float) -> float:
    for tope, cuota in CUOTA_AUTONOMO:
        if tope is None or neto_mes <= tope:
            return cuota
    return CUOTA_AUTONOMO[-1][1]


def coste_jornada(sector: dict) -> float:
    """Coste anual para la empresa de una persona a jornada completa, nunca por debajo del SMI."""
    return max(sector["coste_jornada_2024"] * sector["subida_salarial"], COSTE_MINIMO_JORNADA)


def estacionalidad(serie: str | None) -> list[float]:
    """Índice de cada mes (media 1) en Castilla-La Mancha. Sin serie oficial, un año plano."""
    if not serie:
        return [1.0] * 12
    region = INE["estacionalidad"]["region"]["servicios" if serie in
                                             ("hosteleria", "profesional", "consultoria", "oficina") else "comercio"]
    bruto = [a * b for a, b in zip(INE["estacionalidad"][serie], region)]
    media = sum(bruto) / 12
    return [round(v / media, 3) for v in bruto]


# ---------------------------------------------------------------- fuentes
def _ine(tabla: int) -> str:
    return f"https://www.ine.es/jaxiT3/Tabla.htm?t={tabla}"


def _n(valor: float, dec: int = 0) -> str:
    return f"{valor:,.{dec}f}".replace(",", "·").replace(".", ",").replace("·", ".")


def fuentes() -> list[dict]:
    """Cada dato real, con un valor de muestra, el año y dónde comprobarlo."""
    s, u, z = INE["sectores"], INE["urbanos"], SECCIONES["zonas"]
    f = lambda grupo, dato, valor, ano, quien, url, uso: {  # noqa: E731
        "grupo": grupo, "dato": dato, "valor": valor, "ano": ano, "fuente": quien, "url": url, "uso": uso}
    return [
        f("La ciudad", "Habitantes del municipio", _n(POB_MUNICIPIO), "2026", "INE, Padrón", _ine(2902),
          "Saber cuántos vecinos hay que repartir"),
        f("La ciudad", "Vecinos de cada sección censal", "62 secciones, de 875 a 2.057 vecinos", "2024",
          "INE, Atlas de renta", _ine(31249), "Poner a cada vecino en su barrio"),
        f("La ciudad", "Renta neta por persona", f"{_n(z['talavera']['renta'])} € (España, {_n(z['es']['renta'])} €)",
          "2024", "INE, Atlas de renta", _ine(31241), "Saber cuánto puede gastar cada barrio"),
        f("La ciudad", "Paro y actividad", f"{_n(u['paro_pct']['valor'], 1)}% de paro, "
          f"{_n(u['actividad_pct']['valor'], 1)}% de actividad", str(u["paro_pct"]["ano"]),
          "INE, Indicadores Urbanos", _ine(69303), "Contar los viajes al trabajo"),
        f("La ciudad", "Van al trabajo andando", f"{_n(u['trabajo_a_pie_pct']['valor'])}%",
          str(u["trabajo_a_pie_pct"]["ano"]), "INE, Indicadores Urbanos", _ine(69306), "Saber cuántos de esos viajes son a pie"),
        f("La ciudad", "Viajes internos a pie", f"{_n(A_PIE * 100, 1)}%", "2024",
          "PMUS de Talavera, diagnóstico", "", "Repartir a los clientes entre andando y en coche"),
        f("La ciudad", "Viajes que son la vuelta a casa", "46 de cada 100", "2018",
          "Encuesta de movilidad de la Comunidad de Madrid", "", "Contar una visita por viaje, no dos"),
        f("La ciudad", "Empresas de comercio, transporte y hostelería",
          _n(INE["municipio"]["empresas"]["Comercio, transporte y hostelería"]), "2026",
          "INE, Directorio de empresas", _ine(82329), "Saber cuánta competencia hay de verdad"),
        f("Los de fuera", "Vienen cada día laborable, y no a trabajar", _n(VIENEN["laborable"]), "2024",
          "Basado en datos abiertos MITMA (viajes medidos con móviles)", "https://movilidad-opendata.mitma.es/",
          "Contar la gente de fuera que anda por la calle"),
        f("La ciudad", "A qué hora se mueve la gente",
          f"la hora punta es de {MOVILIDAD['horas'].index(max(MOVILIDAD['horas']))}:00 a "
          f"{MOVILIDAD['horas'].index(max(MOVILIDAD['horas'])) + 1}:00", "2024",
          "Basado en datos abiertos MITMA (viajes medidos con móviles)", "https://movilidad-opendata.mitma.es/",
          "Repartir el paso de cada calle por horas"),
        f("La ciudad", "Cuánto baja el fin de semana",
          f"el sábado hay el {_n(MOVILIDAD['finde']['sabado'] * 100)}% de los viajes de un laborable; el domingo, el "
          f"{_n(MOVILIDAD['finde']['domingo'] * 100)}%", "2024",
          "Basado en datos abiertos MITMA (viajes medidos con móviles)", "https://movilidad-opendata.mitma.es/",
          "Calcular el paso del sábado y del domingo"),
        f("La ciudad", "Locales que faltaban en el mapa", _n(len(LOCALES["nuevos"])), "dic. 2026",
          "Overture Maps Places", "https://docs.overturemaps.org/guides/places/",
          "Poner a la competencia donde está"),
        f("Los de fuera", "Turistas que duermen en Talavera",
          _n(TURISMO["nacionales"]["total"] + TURISMO["extranjeros"]["total"]), "2025",
          "INE, turismo con móviles", "https://www.ine.es/experimental/turismo_moviles/experimental_turismo_moviles.htm",
          "Contar la gente de fuera"),
        f("Los de fuera", "Comarca que compra aquí", f"{_n(COMPRADORES_COMARCA)} habitantes equivalentes", "2026",
          "Cálculo propio con padrón y empresas del INE (ley de Reilly)", _ine(29005), "Contar los clientes de los pueblos"),
        f("El negocio", f"Ventas, compras y personal de {len(INE['ventas_local'])} actividades",
          f"una cafetería media de la región vende {_n(s['cafeteria']['ventas_local_clm'])} € al año", "2024",
          "INE, Estadística Estructural de Empresas: Comercio", _ine(36194), "Saber lo que vende un negocio normal"),
        f("El negocio", "Lo mismo en hostelería y servicios",
          f"las compras se llevan el {_n(s['restaurante']['compras_pct'] * 100)}% en un restaurante", "2024",
          "INE, Estadística Estructural de Empresas: Servicios", _ine(36179), "Calcular márgenes y gastos"),
        f("El negocio", "Cuántas empresas aguantan cinco años",
          f"{_n(INE['supervivencia']['56'][4] * 100)}% en hostelería, {_n(INE['supervivencia']['47'][4] * 100)}% "
          "en comercio", "nacidas en 2019", "INE, Demografía Armonizada de Empresas",
          "https://www.ine.es/jaxi/Tabla.htm?tpx=82469", "Comparar el riesgo calculado con el real"),
        f("El negocio", "Meses buenos y malos", "índices de 2023 a 2025", "2023–2025",
          "INE, Índices de Comercio y de Servicios", _ine(60094), "Repartir las ventas por meses"),
        f("El negocio", "Alquiler de locales", "27 anuncios situados en su calle", "dic. 2026", "idealista", "",
          "Calcular el alquiler según metros y paso"),
        f("El cliente", "Gasto por persona en cada cosa",
          f"{_n(INE['gasto']['por_tipo']['cafeteria']['eur_persona'])} € al año en bares y cafeterías", "2025",
          "INE, Encuesta de Presupuestos Familiares", _ine(73781), "Saber qué mercado hay en la ciudad"),
        f("El cliente", "Gasto por persona en Castilla-La Mancha",
          f"{_n(INE['gasto']['grupos_clm']['Total'])} €", "2025", "INE, Encuesta de Presupuestos Familiares",
          _ine(73992), "Ajustar el gasto a la región"),
        f("El cliente", "Ticket en restaurantes", "16,5 € de lunes a jueves; casi 23 € de viernes a domingo", "2025",
          "CaixaBank Research", "https://www.caixabankresearch.com/es/analisis-sectorial/turismo/"
          "del-menu-del-dia-al-sabado-noche-patrones-intrasemanales-del-consumo", "Pasar de ventas a clientes"),
        f("El cliente", "Gasto por visita a un bar o restaurante", "unos 6 €", "2025", "Circana", "",
          "Pasar de ventas a clientes en cafeterías"),
        f("El cliente", "Compra media en el súper", "19,4 €", "2025", "Ministerio de Agricultura", "",
          "Pasar de ventas a clientes en supermercados"),
        f("El cliente", "Precios", f"{_n((IPC_2024 - 1) * 100, 1)}% más que en 2024", "nov. 2026", "INE, IPC",
          _ine(76125), "Llevar todo a euros de noviembre de 2026"),
        f("Las normas", "Salario mínimo", "1.286 € en 14 pagas", "2027", "Real Decreto 1013/2026",
          "https://www.laboral-social.com/subida-smi-2027-salario-minimo-1286-euros", "Poner un suelo al coste de cada empleado"),
        f("Las normas", "Cuota de autónomos", "de 207 a 609 € al mes", "2027", "Seguridad Social, 15 tramos", "",
          "Restar lo que paga el dueño cada mes"),
        f("Las normas", "Tarifa plana para nuevos autónomos", "unos 90 € al mes el primer año", "2027",
          "Seguridad Social", "", "Calcular la caja de los tres primeros años"),
        f("Las normas", "Ayudas de la Junta a nuevos autónomos", "960 € de cuota, 3.000 € para empezar y 960 € el segundo año", "2027",
          "Decreto 25/2025 y convocatoria de 2026; los importes de 2027, según la prensa",
          "https://www.elespanol.com/eldigitalcastillalamancha/economia/20261223/castilla-la-mancha-moviliza-millones-euros-"
          "impulsar-empleo-emprendimiento-inclusion/1003744505715_0.html", "Calcular la caja de los tres primeros años"),
        f("Las normas", "Ayuda del Ayuntamiento a nuevos autónomos", "2.000 €", "nov. 2026", "Ayuntamiento de Talavera (IPETA)",
          AYUDAS[2]["url"], "Calcular la caja de los tres primeros años"),
        f("Las normas", "Fianza de un local", "2 meses", "vigente", "Ley de Arrendamientos Urbanos, art. 36",
          "https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003", "Calcular el dinero para abrir"),
        f("Las normas", "Sueldo medio en la región", f"{_n(INE['salarios']['clm_media'])} € brutos al año", "2024",
          "INE, Encuesta de Estructura Salarial", _ine(28191), "Comparar lo que te queda"),
        f("La obra", "Reformar una cafetería", "650 €/m²", "2026", "habitissimo",
          "https://www.habitissimo.es/presupuestos/reformar-cafeteria", "Calcular el dinero para abrir"),
        f("La obra", "Reformar un restaurante", "500 €/m²", "2026", "habitissimo",
          "https://www.habitissimo.es/presupuestos/reforma-restaurante", "Calcular el dinero para abrir"),
        f("La obra", "Reformar una peluquería", "de 400 a 600 €/m²", "2026", "habitissimo",
          "https://www.habitissimo.es/presupuestos/reformar-peluqueria", "Calcular el dinero para abrir"),
    ]


#: Lo que no tiene una fuente detrás. La app lo enseña junto a los datos.
SUPUESTOS = [
    ("Hasta dónde camina el cliente", "de 450 a 1.200 m según el negocio; 2.500 m en coche"),
    ("Cuánto ayuda el paso por delante", "el doble de peatones suma entre un 4% y un 19% de ventas"),
    ("Qué pasa con quien va y te encuentra cerrado", "vuelve a otra hora el 30% si compra al pasar, la mitad si es una tienda y el 70% si "
     "va a propósito"),
    ("A qué hora abre cada local del mapa", "el horario típico de su tipo de negocio, no el suyo; el comercio de "
     "menos de seis personas cierra de 14 a 17 y los domingos solo abren bares, panaderías, ocio, hoteles y gasolineras"),
    ("Cuánto puede variar un año malo", "un 30% del margen bruto arriba o abajo"),
    ("Cuánto aguanta una persona", "un 25% más de ventas que la media de su sector antes de contratar"),
    ("Cuántos de los que vienen de fuera andan por la calle", "el 47%, como los vecinos; el resto va en coche hasta la puerta"),
    ("Tamaño de las grandes cadenas", "de 4 a 120 personas por tienda; lo que falta hasta la plantilla del INE se reparte entre los demás locales"),
    ("Cuánto mercado hay cuando sobran locales", "si hay más de los que tocan por población, la mitad del exceso trae "
     "clientes nuevos y la otra mitad reparte los que hay"),
    ("Cuánto compra un turista", "en bares, el triple que un vecino; en cerámica, 40 veces más"),
    ("Ticket de cada negocio", "salvo restaurantes, bares y supermercados, es una cifra de trabajo: solo cambia el número de clientes"),
    ("Equipo y primer género", "una cifra por tipo de negocio, a la vista en su ficha"),
    ("Cuánto se tarda en vender lo normal", "seis meses, empezando por la mitad; se puede cambiar"),
    ("Cuántos llegan a cinco años en tu sitio", "la media del INE, movida según el riesgo que calcula el simulador"),
    ("Cuándo llegan las ayudas", "a los nueve meses las del primer año y a los 21 las del segundo"),
    ("Paso de cada calle", "sale del modelo; no hay aforos públicos. En «Contar gente» puedes corregirlo con los tuyos"),
]
