"""Los datos reales del simulador, cada uno con su fuente.

Las estadísticas del INE vienen de ``datos/*.json`` (las descargan ``scripts/estadisticas_ine.py`` y
``scripts/territorio_ine.py``). Aquí se leen y se añaden las cifras legales y de mercado que no
publica el INE. Lo que no tiene fuente está en ``SUPUESTOS`` y se enseña como tal en la app.
"""
from __future__ import annotations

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

#: Empresas de comercio, transporte y hostelería por habitante, Talavera frente a Castilla-La Mancha.
POB_MUNICIPIO = 84_757
DENSIDAD = (INE["municipio"]["empresas"]["Comercio, transporte y hostelería"] / POB_MUNICIPIO
            / (INE["municipio"]["clm_comercio_transporte_hosteleria"] / POB_CLM))

#: Gente de fuera un día cualquiera: turistas que duermen aquí y vecinos de la comarca que vienen
#: a comprar una vez por semana (la frecuencia es un supuesto).
TURISTAS_DIA = (TURISMO["nacionales"]["total"] + TURISMO["extranjeros"]["total"]) / 365
COMPRADORES_COMARCA = COMARCA["equivalentes"]
VISITANTES_DIA = TURISTAS_DIA + COMPRADORES_COMARCA / 7

#: Reparto a pie / en coche de los viajes dentro de la ciudad (PMUS de Talavera).
A_PIE = 0.4733
#: De cada 100 viajes, 45,9 son la vuelta a casa (encuesta EDM2018: el 91,8% tiene la casa en un extremo).
IDA = 1 - 0.918 / 2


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
    ("Cuánto puede variar un año malo", "un 30% del margen bruto arriba o abajo"),
    ("Cuánto aguanta una persona", "un 25% más de ventas que la media de su sector antes de contratar"),
    ("Cada cuánto viene la comarca", "una vez por semana"),
    ("Cuánto compra un turista", "en bares, el triple que un vecino; en cerámica, 40 veces más"),
    ("Ticket de cada negocio", "salvo restaurantes, bares y supermercados, es una cifra de trabajo: solo cambia el número de clientes"),
    ("Equipo y primer género", "una cifra por tipo de negocio, a la vista en su ficha"),
    ("Cuánto se tarda en vender lo normal", "seis meses, empezando por la mitad; se puede cambiar"),
    ("Cuántos llegan a cinco años en tu sitio", "la media del INE, movida según el riesgo que calcula el simulador"),
    ("Paso de cada calle", "sale del modelo; no hay aforos públicos con los que contrastarlo"),
]
