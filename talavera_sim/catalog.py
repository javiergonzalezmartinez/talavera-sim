"""Catálogo de tipos de negocio que la app deja probar en cualquier calle.

Cada tipo lleva dos clases de números:

* los **reales** (``real``): ventas por persona, compras, sueldos, tamaño, supervivencia y gasto de los
  hogares de su actividad, sacados del INE para Castilla-La Mancha;
* los de **trabajo**: metros, personas, ticket, hasta dónde camina el cliente… Están a la vista y se
  pueden tocar en la propia app.

``canal`` dice cuánto le ayuda la gente que pasa por delante:

* ``destino``  la gente va expresamente
* ``mixto``    mitad y mitad
* ``flujo``    vive del que pasa
* ``b2b``      no depende del peatón: vende a empresas
"""
from __future__ import annotations

from . import datos
from . import economics as eco

#: Cuánto suben las ventas con el paso: (peatones / paso normal) elevado a este número.
EFECTO_PASO = {"destino": 0.05, "mixto": 0.15, "flujo": 0.25, "b2b": 0.0}

HOST = {"iva": 0.10, "dias": 26, "serie": "hosteleria", "turistas": 3.0, "comarca": 0.5}
TIENDA = {"iva": 0.21, "dias": 25, "obra_m2": 300, "stock_meses": 1.5, "equipo": 5000, "comarca": 1.0}
SERVICIO = {"iva": 0.21, "dias": 22, "comarca": 0.3}

CATALOG = [
    {
        "id": "cafeteria", "nombre": "Cafetería / bar de barrio", "canal": "mixto", **HOST,
        "cats": ["hosteleria"], "ticket": 6.0, "m2": 70, "personal": 2, "horario": [8, 23],
        "obra_m2": 650, "equipo": 18000, "beta": 700,
        "compite": {"bar": 1.0, "restaurante": 0.25, "panaderia": 0.15},
        "nota": "Vive del paso de la mañana y de la clientela fija del barrio.",
    },
    {
        "id": "restaurante", "nombre": "Restaurante", "canal": "destino", **HOST, "comarca": 1.0,
        "cats": ["hosteleria"], "ticket": 19.0, "m2": 140, "personal": 5, "horario": [13, 24],
        "obra_m2": 500, "equipo": 35000, "beta": 900,
        "compite": {"restaurante": 1.0, "bar": 0.25},
        "nota": "La ubicación importa menos que el concepto; el centro y los ejes de oficinas ayudan.",
    },
    {
        "id": "panaderia", "nombre": "Panadería / pastelería", "canal": "flujo", **TIENDA,
        "cats": ["panaderia"], "ticket": 4.0, "iva": 0.06, "dias": 26, "m2": 60, "personal": 2,
        "horario": [7, 20], "obra_m2": 500, "equipo": 20000, "stock_meses": 0.25, "beta": 450, "comarca": 0.3,
        "serie": "alimentacion", "compite": {"panaderia": 1.0, "supermercado": 0.08, "alimentacion": 0.1},
        "nota": "Negocio de proximidad puro: 300 m de radio valen más que cualquier avenida.",
    },
    {
        "id": "super_proximidad", "nombre": "Supermercado de proximidad", "canal": "destino", **TIENDA,
        "cats": ["supermercado"], "ticket": 19.4, "iva": 0.07, "dias": 26, "m2": 250, "personal": 6,
        "horario": [9, 21], "equipo": 60000, "stock_meses": 0.75, "beta": 450, "comarca": 0.3, "serie": "super",
        "compite": {"supermercado": 1.0, "fruteria": 0.6, "carniceria": 0.6, "alimentacion": 0.5,
                    "panaderia": 0.3},
        "nota": "Necesita densidad residencial; canibaliza a los supermercados del entorno.",
    },
    {
        "id": "gourmet", "nombre": "Tienda gourmet con degustación y eventos", "canal": "mixto", **TIENDA,
        "cats": ["alimentacion_otros", "hosteleria"], "ticket": 20.0, "iva": 0.10, "m2": 120, "personal": 1.5,
        "horario": [10, 22], "equipo": 12000, "beta": 700, "turistas": 3.0, "serie": "alimentacion",
        "compite": {"alimentacion": 1.0, "bebidas": 1.0, "carniceria": 0.4, "supermercado": 0.08, "bar": 0.1},
        "eventos": {"por_mes": 3, "personas": 22, "ticket": 32.0},
        "nota": "Mitad tienda, mitad sala: tienda para el paso diario, catas y eventos para el ticket alto.",
    },
    {
        "id": "consultoria", "nombre": "Consultoría / servicios profesionales", "canal": "b2b",
        "cats": ["oficinas"], "ticket": 9000.0, "iva": 0.21, "dias": 21, "m2": 60, "personal": 2,
        "horario": [8, 19], "obra_m2": 200, "equipo": 6000, "serie": "consultoria", "b2b": {},
        "nota": "No vive del peatón, vive de las empresas. La calle solo cambia el alquiler.",
    },
    {
        "id": "peluqueria", "nombre": "Peluquería / estética", "canal": "destino", **SERVICIO,
        "cats": ["servicios_personales"], "ticket": 24.0, "m2": 40, "personal": 1.5, "horario": [9, 20], "partido": 1,
        "obra_m2": 500, "equipo": 8000, "beta": 600, "compite": {"peluqueria": 1.0},
        "nota": "Clientela de barrio con cita previa; el escaparate a pie de calle sigue sumando.",
    },
    {
        "id": "farmacia", "nombre": "Farmacia", "canal": "destino", **TIENDA, "iva": 0.06, "comarca": 0.3,
        "cats": ["salud"], "ticket": 17.0, "m2": 90, "personal": 3, "horario": [9, 21], "partido": 1, "equipo": 40000,
        "beta": 700, "serie": "otros", "compite": {"farmacia": 1.0, "cosmetica": 0.1, "ortopedia": 0.2},
        "nota": "Muy regulada: no se puede abrir donde se quiera, y el traspaso de la licencia no está en la "
                "cuenta. El modelo dice dónde encajaría.",
    },
    {
        "id": "moda", "nombre": "Tienda de ropa", "canal": "mixto", **TIENDA, "serie": "otros",
        "cats": ["moda"], "ticket": 38.0, "m2": 110, "personal": 2, "horario": [10, 21], "partido": 1, "stock_meses": 3,
        "beta": 900, "compite": {"ropa": 1.0, "calzado": 0.3, "deportes": 0.2, "bazar": 0.1},
        "nota": "Depende del eje comercial: cuanto más cerca del núcleo, mejor.",
    },
    {
        "id": "floristeria", "nombre": "Floristería", "canal": "flujo", **TIENDA, "iva": 0.10, "serie": "otros",
        "cats": ["hogar"], "ticket": 20.0, "m2": 45, "personal": 1.5, "horario": [9, 20], "partido": 1, "stock_meses": 0.5,
        "beta": 700, "compite": {"flores_mascotas": 1.0},
        "nota": "El paso peatonal y un sitio para aparcar cinco minutos valen oro.",
    },
    {
        "id": "libreria", "nombre": "Librería / papelería", "canal": "mixto", **TIENDA, "iva": 0.10,
        "cats": ["otros_comercio"], "ticket": 12.0, "m2": 80, "personal": 1, "horario": [9, 20], "partido": 1, "stock_meses": 3,
        "beta": 700, "serie": "cultura", "compite": {"papeleria": 1.0, "libreria": 1.0, "juguetes": 0.2},
        "nota": "Un colegio o un instituto al lado cambia el resultado, y el modelo no lo tiene en cuenta.",
    },
    {
        "id": "gimnasio", "nombre": "Gimnasio pequeño / estudio", "canal": "destino", **SERVICIO,
        "cats": ["ocio_cultura"], "ticket": 35.0, "m2": 80, "personal": 1, "horario": [7, 22], "unidad": "socios",
        "obra_m2": 300, "equipo": 15000, "beta": 1200, "compite": {"gimnasio": 1.0},
        "nota": "El ticket es la cuota del mes. Las cadenas grandes no están en estas cifras: el gimnasio medio "
                "del INE es un estudio pequeño.",
    },
    {
        "id": "coworking", "nombre": "Coworking / oficinas compartidas", "canal": "b2b",
        "cats": ["oficinas"], "ticket": 180.0, "iva": 0.21, "dias": 21, "m2": 200, "personal": 1,
        "horario": [7, 21], "obra_m2": 300, "equipo": 15000, "serie": "oficina",
        "unidad": "puestos ocupados",
        "b2b": {"puestos": 18, "ocupacion": 0.6},
        "nota": "Se mide en puestos ocupados, no en visitas.",
    },
    {
        "id": "ceramica", "nombre": "Tienda de cerámica de Talavera", "canal": "mixto", **TIENDA,
        "cats": ["otros_comercio", "ocio_cultura"], "ticket": 30.0, "m2": 80, "personal": 1, "horario": [10, 20], "partido": 1,
        "stock_meses": 3, "beta": 900, "turistas": 40.0, "serie": "otros",
        "compite": {"otro_comercio:pottery": 1.0, "otro_comercio:craft": 1.0, "otro_comercio:gift": 1.0,
                    "otro_comercio:art": 0.7, "muebles:houseware": 0.5, "muebles:interior_decoration": 0.4},
        "nota": "Producto local con tirón turístico: suma mucho estar en el eje del centro histórico.",
    },
    {
        "id": "heladeria", "nombre": "Heladería", "canal": "flujo", **HOST,
        "cats": ["hosteleria"], "ticket": 4.5, "m2": 35, "personal": 1.5, "horario": [12, 24],
        "obra_m2": 650, "equipo": 20000, "beta": 700,
        "compite": {"restaurante:ice_cream": 1.0, "restaurante": 0.15, "bar": 0.15, "panaderia": 0.15},
        "nota": "La cuenta es la media del año. El INE no publica un índice de heladerías: aquí lleva el de la "
                "hostelería, que es mucho más plano.",
    },
    {
        "id": "ferreteria", "nombre": "Ferretería / bricolaje", "canal": "destino", **TIENDA, "serie": "hogar",
        "cats": ["hogar"], "ticket": 18.0, "m2": 160, "personal": 2, "horario": [8, 20], "partido": 1, "stock_meses": 3,
        "beta": 900, "compite": {"ferreteria": 1.0, "bazar": 0.1, "muebles": 0.05},
        "nota": "Carga y aparcamiento pesan más que el escaparate.",
    },
    {
        "id": "dental", "nombre": "Clínica dental", "canal": "destino", **SERVICIO, "iva": 0.0, "comarca": 1.0,
        "cats": ["salud"], "ticket": 130.0, "dias": 21, "m2": 110, "personal": 3, "horario": [9, 20], "partido": 1,
        "obra_m2": 600, "equipo": 60000, "beta": 1200, "compite": {"dentista": 1.0},
        "nota": "Cita previa: el ticket manda, la calle solo tiene que dar acceso y confianza.",
    },
    {
        "id": "academia", "nombre": "Academia / clases", "canal": "destino", **SERVICIO, "iva": 0.0,
        "cats": ["educacion"], "ticket": 60.0, "dias": 21, "m2": 70, "personal": 1.5, "horario": [16, 21],
        "unidad": "alumnos", "obra_m2": 200, "equipo": 5000, "beta": 1200, "edad": "menores",
        "compite": {"academia": 1.0},
        "nota": "El ticket es la cuota del mes. Cuentan sobre todo los barrios con menores de 18 años.",
    },
    {
        "id": "optica", "nombre": "Óptica", "canal": "mixto", **TIENDA, "iva": 0.10, "serie": "otros",
        "cats": ["salud"], "ticket": 150.0, "m2": 70, "personal": 1.5, "horario": [10, 20], "partido": 1, "equipo": 25000,
        "beta": 900, "compite": {"otro_comercio:optician": 1.0, "otro_comercio:optometrist": 1.0},
        "nota": "Eje comercial con paso alto y ticket alto: pocas visitas, mucho margen.",
    },
    {
        "id": "mascotas", "nombre": "Tienda de mascotas / veterinaria", "canal": "destino", **SERVICIO,
        "cats": ["otros_comercio", "salud"], "ticket": 35.0, "dias": 25, "m2": 90, "personal": 2,
        "horario": [10, 20], "partido": 1, "obra_m2": 400, "equipo": 25000, "stock_meses": 1, "beta": 900, "comarca": 0.6,
        "serie": "comercio", "compite": {"veterinario": 1.0, "flores_mascotas": 0.3},
        "nota": "Barrio residencial con aparcamiento fácil.",
    },
    {
        "id": "copas", "nombre": "Bar de copas / coctelería", "canal": "destino", **HOST, "comarca": 1.0,
        "cats": ["hosteleria"], "ticket": 9.0, "dias": 18, "m2": 110, "personal": 2.5, "horario": [20, 26],
        "obra_m2": 500, "equipo": 18000, "beta": 900,
        "compite": {"bar:pub": 1.0, "bar:nightclub": 1.0, "bar:bar": 0.4, "restaurante": 0.1},
        "nota": "La noche se concentra en muy pocas calles: el modelo lo muestra en el mapa de las 23 h.",
    },
    {
        "id": "taller", "nombre": "Taller mecánico / automoción", "canal": "destino", **SERVICIO, "comarca": 1.0,
        "cats": ["automocion"], "ticket": 180.0, "m2": 180, "personal": 2.5, "horario": [8, 19], "partido": 1,
        "obra_m2": 200, "equipo": 40000, "stock_meses": 0.5, "beta": 1200, "compite": {"taller": 1.0},
        "nota": "No vive del escaparate, vive de la avería: manda el acceso en coche y que se pueda aparcar.",
    },
    {
        "id": "custom", "nombre": "Negocio a medida (tú pones los números)", "canal": "mixto", **TIENDA,
        "cats": ["otros_comercio"], "ticket": 20.0, "m2": 90, "personal": 2, "horario": [9, 20], "beta": 700,
        "serie": "comercio", "compite": {"otro_comercio": 1.0},
        "nota": "Parte de la tienda media de la región. Ajusta tirón, margen, metros y personas.",
    },
]

#: Con qué gasto de los hogares sube o baja la demanda de cada tipo según la renta del barrio.
GRUPO_GASTO = {
    "cafeteria": "Restaurantes y servicios de alojamiento", "copas": "Restaurantes y servicios de alojamiento",
    "restaurante": "Restaurantes y servicios de alojamiento", "heladeria": "Restaurantes y servicios de alojamiento",
    "panaderia": "Alimentos y bebidas no alcohólicas", "gourmet": "Alimentos y bebidas no alcohólicas",
    "super_proximidad": "Alimentos y bebidas no alcohólicas", "farmacia": "Sanidad", "optica": "Sanidad",
    "dental": "Sanidad", "moda": "Vestido y calzado", "academia": "Servicios de educación",
    "peluqueria": "Cuidado personal, protección social, y bienes y servicios diversos",
    "ferreteria": "Muebles, artículos del hogar y artículos para el mantenimiento corriente del hogar",
    "ceramica": "Muebles, artículos del hogar y artículos para el mantenimiento corriente del hogar",
}
GRUPO_GASTO["taller"] = "Transporte"
GASTO_DEFECTO = "Actividades recreativas, deporte y cultura"


def _real(t: dict) -> dict:
    """Los datos del INE de su actividad, ya en euros de noviembre de 2026."""
    s = datos.INE["sectores"][t["id"]]
    g = datos.INE["gasto"]["por_tipo"].get(t["id"])
    ipc = datos.IPC_2024
    return {
        "actividad": s["actividad"],
        "ventas_jornada": round(s["ventas_jornada"] * ipc),
        "ventas_local": round(s["ventas_local_clm"] * ipc), "ocupados_local": s["ocupados_local_clm"],
        "locales_talavera": round(s["locales_clm"] / datos.POB_CLM * datos.POB_MUNICIPIO * datos.DENSIDAD),
        "ventas_empresa_es": round(s["ventas_empresa_es"] * ipc), "empresas_es": s["empresas_es"],
        "compras_pct": s["compras_pct"], "exteriores_pct": s["exteriores_pct"],
        "otros_pct": round(s["exteriores_pct"] * (1 - s["alquiler_pct_exteriores"]), 4),
        "excedente_pct": s["excedente_micro_pct"],
        "coste_jornada": round(datos.coste_jornada(s)),
        "coste_real_2024": s["coste_jornada_2024"],
        "supervivencia": datos.INE["supervivencia"].get(str(s["division"])),
        "gasto_persona": round(g["eur_persona"] * datos.INE["gasto"]["clm_sobre_es"] * datos.IPC_2025, 1) if g else None,
        "partidas": g["partidas"] if g else {},
        "elasticidad": datos.INE["gasto"]["elasticidad"][GRUPO_GASTO.get(t["id"], GASTO_DEFECTO)],
    }


for _t in CATALOG:
    _t.setdefault("stock_meses", 0.0)
    _t.setdefault("turistas", 0.0)
    _t["meses"] = datos.estacionalidad(_t.get("serie"))
    _t["real"] = _real(_t)

#: Margen antes de sueldos y alquiler: lo que queda de cada euro vendido tras pagar las compras.
MARGEN = {t["id"]: round(1 - t["real"]["compras_pct"], 3) for t in CATALOG}

COSTS = {
    "holgura": 1.25,             # ventas por persona, sobre la media del sector, antes de contratar
    "otros_fijos": 0.5,          # parte de los otros gastos que se paga aunque se venda menos
    "meses_fianza": datos.MESES_FIANZA, "meses_adelantados": 1,
    "smi_mes": round(datos.SMI_MES, 2), "coste_minimo_jornada": round(datos.COSTE_MINIMO_JORNADA),
    "cuota_autonomo": [[t, c] for t, c in datos.CUOTA_AUTONOMO],
    "tarifa_plana": datos.TARIFA_PLANA, "meses_tarifa_plana": 12,
    # de los que vendrían con la puerta cerrada, cuántos vuelven a otra hora, según a qué se va
    "vuelven": {"flujo": 0.3, "mixto": 0.5, "destino": 0.7},
    "horas_jornada": 1780,       # horas al año de una jornada completa: 40 a la semana menos vacaciones y festivos
    "sigma": 0.30,               # desviación del margen bruto de un año a otro
    "alquiler": eco.ALQUILER,
}

#: Horario típico de los locales que ya hay (apertura y cierre; más de 24 pasa de medianoche). Es un supuesto.
HORARIOS = {
    "gasolinera": (6, 23), "carniceria": (9, 21), "fruteria": (9, 21),
    "hosteleria": (8, 24), "panaderia": (7, 20), "supermercado": (9, 21),
    "moda": (10, 21), "hogar": (10, 21), "otros_comercio": (10, 20),
    "servicios_personales": (9, 20), "salud": (9, 21), "banca": (8.5, 14),
    "oficinas": (8, 19), "educacion": (8, 17), "automocion": (9, 19),
    "ocio_cultura": (17, 24), "alimentacion_otros": (9, 21), "administracion": (8, 15),
    "alojamiento": (0, 24),
}


#: Los que cierran de 14 a 17 si son pequeños. Los grandes y las cadenas abren seguido. También es un supuesto.
PARTIDO = {"menos_de": 6, "tipos": ["carniceria", "fruteria", "moda", "hogar", "otros_comercio", "servicios_personales",
                                    "salud", "automocion", "alimentacion_otros"]}

#: Los que suelen abrir los domingos. El resto cierra, salvo los pocos festivos autorizados.
DOMINGO = ["hosteleria", "panaderia", "ocio_cultura", "alojamiento", "gasolinera"]


def horario_de(categoria: str, sector: str | None = None, valor: str | None = None,
               personas: float = 0) -> tuple[float, float, bool]:
    """Apertura, cierre y si cierra a mediodía: lo de su tipo en el catálogo o, si no está, lo de su sector."""
    pequeno = personas < PARTIDO["menos_de"]
    if sector:
        for clave in (f"{sector}:{valor}", sector):
            for t in CATALOG:
                if t["id"] != "custom" and t.get("compite", {}).get(clave) == 1:
                    return (*t["horario"], pequeno and bool(t.get("partido")))
    clave = sector if sector in HORARIOS else categoria
    return (*HORARIOS.get(clave, (9, 20)), pequeno and clave in PARTIDO["tipos"])
