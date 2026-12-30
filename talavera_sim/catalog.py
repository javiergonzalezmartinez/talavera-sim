"""Catálogo de tipos de negocio que la app deja probar en cualquier calle.

Cada arquetipo lleva sus parámetros por defecto y el canal por el que capta clientes:

* ``destino``  la gente va expresamente (modelo Huff sobre la demanda de la ciudad)
* ``flujo``    vive del que pasa por delante (captura sobre el paso peatonal de la calle)
* ``mixto``    suma las dos cosas (tienda + degustaciones, por ejemplo)
* ``b2b``      no depende del peatón: depende del tejido de empresas

Los valores son supuestos de trabajo, no datos oficiales: están a la vista y se
pueden tocar en la propia app.
"""
from __future__ import annotations

CATALOG = [
    {
        "id": "cafeteria", "nombre": "Cafetería / bar de barrio", "canal": "mixto",
        "cats": ["hosteleria"], "atraccion": 1.6, "ticket": 7.5, "conversion": 0.92,
        "m2": 70, "personal": 2, "captura": 0.018, "horario": [8, 23],
        "nota": "Vive del paso de la mañana y de la clientela fija del barrio.",
    },
    {
        "id": "restaurante", "nombre": "Restaurante", "canal": "destino",
        "cats": ["hosteleria"], "atraccion": 3.5, "ticket": 24.0, "conversion": 0.95,
        "m2": 140, "personal": 4, "captura": 0.006, "horario": [13, 24],
        "nota": "La ubicación importa menos que el concepto; el centro y los ejes de oficinas ayudan.",
    },
    {
        "id": "panaderia", "nombre": "Panadería / pastelería", "canal": "flujo",
        "cats": ["panaderia"], "atraccion": 1.2, "ticket": 5.5, "conversion": 0.95,
        "m2": 60, "personal": 2, "captura": 0.012, "horario": [7, 20],
        "nota": "Negocio de proximidad puro: 300 m de radio valen más que cualquier avenida.",
    },
    {
        "id": "super_proximidad", "nombre": "Supermercado de proximidad", "canal": "destino",
        "cats": ["supermercado"], "atraccion": 12.0, "ticket": 19.0, "conversion": 0.88,
        "m2": 250, "personal": 5, "captura": 0.015, "horario": [9, 21],
        "nota": "Necesita densidad residencial; canibaliza a los supermercados del entorno.",
    },
    {
        "id": "gourmet", "nombre": "Tienda gourmet con degustación y eventos", "canal": "mixto",
        "cats": ["alimentacion_otros", "hosteleria"], "atraccion": 1.6, "ticket": 17.0,
        "conversion": 0.45, "m2": 120, "personal": 2, "captura": 0.006, "horario": [10, 22],
        "eventos": {"por_mes": 3, "personas": 22, "ticket": 32.0},
        "nota": "Mitad tienda, mitad sala: retail para el paso diario, catas y eventos para el ticket alto.",
    },
    {
        "id": "consultoria", "nombre": "Consultoría / servicios profesionales", "canal": "b2b",
        "cats": ["oficinas"], "atraccion": 2.0, "ticket": 9000.0, "conversion": 1.0,
        "m2": 90, "personal": 2, "captura": 0.0, "horario": [8, 19],
        "b2b": {"clientes_por_ano": 0.012, "retainer": 0.35, "cuota_mes": 320.0},
        "nota": "No vive del peatón: vive de la base de empresas. La calle solo cambia imagen y acceso.",
    },
    {
        "id": "peluqueria", "nombre": "Peluquería / estética", "canal": "destino",
        "cats": ["servicios_personales"], "atraccion": 1.5, "ticket": 22.0, "conversion": 0.95,
        "m2": 60, "personal": 2, "captura": 0.008, "horario": [9, 20],
        "nota": "Clientela de barrio con cita previa; el escaparate a pie de calle sigue sumando.",
    },
    {
        "id": "farmacia", "nombre": "Farmacia", "canal": "destino",
        "cats": ["salud"], "atraccion": 2.5, "ticket": 14.0, "conversion": 0.95,
        "m2": 90, "personal": 3, "captura": 0.015, "horario": [9, 21],
        "nota": "Muy regulada: no se puede abrir donde se quiera, pero el modelo dice dónde encajaría.",
    },
    {
        "id": "moda", "nombre": "Tienda de ropa", "canal": "destino",
        "cats": ["moda"], "atraccion": 2.5, "ticket": 38.0, "conversion": 0.22,
        "m2": 110, "personal": 2, "captura": 0.012, "horario": [10, 21],
        "nota": "Depende del eje comercial: cuanto más cerca del núcleo, mejor.",
    },
    {
        "id": "floristeria", "nombre": "Floristería", "canal": "flujo",
        "cats": ["hogar"], "atraccion": 1.2, "ticket": 17.0, "conversion": 0.9,
        "m2": 45, "personal": 1, "captura": 0.006, "horario": [9, 20],
        "nota": "El paso peatonal y un sitio para aparcar cinco minutos valen oro.",
    },
    {
        "id": "libreria", "nombre": "Librería / papelería", "canal": "destino",
        "cats": ["otros_comercio"], "atraccion": 2.0, "ticket": 14.0, "conversion": 0.6,
        "m2": 100, "personal": 2, "captura": 0.01, "horario": [9, 20],
        "nota": "Cerca de colegios e institutos cambia por completo el resultado.",
    },
    {
        "id": "gimnasio", "nombre": "Gimnasio pequeño / estudio", "canal": "destino",
        "cats": ["ocio_cultura"], "atraccion": 4.0, "ticket": 2.6, "conversion": 1.0,
        "m2": 220, "personal": 2, "captura": 0.004, "horario": [7, 22],
        "nota": "Cuota mensual de ~30 € entre unas 12 visitas al mes: aquí el ticket es el gasto por visita, no la cuota. Pesa el barrio y el aparcamiento.",
    },
    {
        "id": "coworking", "nombre": "Coworking / oficinas compartidas", "canal": "b2b",
        "cats": ["oficinas"], "atraccion": 3.0, "ticket": 180.0, "conversion": 1.0,
        "m2": 200, "personal": 1, "captura": 0.0, "horario": [7, 21],
        "b2b": {"clientes_por_ano": 0.0, "retainer": 1.0, "cuota_mes": 180.0, "puestos": 18,
                "ocupacion": 0.6},
        "nota": "Se mide en puestos ocupados, no en visitas.",
    },
    {
        "id": "ceramica", "nombre": "Tienda de cerámica de Talavera", "canal": "mixto",
        "cats": ["otros_comercio", "ocio_cultura"], "atraccion": 0.9, "ticket": 38.0,
        "conversion": 0.30, "m2": 80, "personal": 1, "captura": 0.008, "horario": [10, 20],
        "nota": "Producto local con tirón turístico: suma mucho estar en el eje del centro histórico.",
    },
    {
        "id": "heladeria", "nombre": "Heladería", "canal": "flujo",
        "cats": ["hosteleria"], "atraccion": 1.0, "ticket": 4.5, "conversion": 0.97,
        "m2": 35, "personal": 2, "captura": 0.012, "horario": [12, 24],
        "nota": "Estacional: el modelo da la media anual, los meses de verano son otro mundo.",
    },
    {
        "id": "ferreteria", "nombre": "Ferretería / bricolaje", "canal": "destino",
        "cats": ["hogar"], "atraccion": 2.0, "ticket": 23.0, "conversion": 0.75,
        "m2": 160, "personal": 2, "captura": 0.006, "horario": [8, 20],
        "nota": "Carga y aparcamiento pesan más que el escaparate.",
    },
    {
        "id": "dental", "nombre": "Clínica dental", "canal": "destino",
        "cats": ["salud"], "atraccion": 3.0, "ticket": 130.0, "conversion": 1.0,
        "m2": 110, "personal": 3, "captura": 0.002, "horario": [9, 20],
        "nota": "Cita previa: el ticket manda, la calle solo tiene que dar acceso y confianza.",
    },
    {
        "id": "academia", "nombre": "Academia / clases", "canal": "destino",
        "cats": ["educacion"], "atraccion": 3.0, "ticket": 60.0, "conversion": 1.0,
        "m2": 150, "personal": 3, "captura": 0.003, "horario": [16, 21],
        "nota": "Cerca de institutos y con aparcamiento: el horario de tarde manda.",
    },
    {
        "id": "optica", "nombre": "Óptica", "canal": "destino",
        "cats": ["salud"], "atraccion": 1.8, "ticket": 140.0, "conversion": 0.35,
        "m2": 70, "personal": 2, "captura": 0.008, "horario": [10, 20],
        "nota": "Eje comercial con paso alto y ticket alto: pocas visitas, mucho margen.",
    },
    {
        "id": "mascotas", "nombre": "Tienda de mascotas / veterinaria", "canal": "destino",
        "cats": ["otros_comercio", "salud"], "atraccion": 1.6, "ticket": 28.0,
        "conversion": 0.7, "m2": 90, "personal": 2, "captura": 0.006, "horario": [10, 20],
        "nota": "Barrio residencial con aparcamiento fácil.",
    },
    {
        "id": "copas", "nombre": "Bar de copas / coctelería", "canal": "destino",
        "cats": ["hosteleria"], "atraccion": 2.5, "ticket": 14.0, "conversion": 0.95,
        "m2": 110, "personal": 3, "captura": 0.004, "horario": [20, 26],
        "nota": "La noche se concentra en muy pocas calles: el modelo lo muestra en el mapa de las 23 h.",
    },
    {
        "id": "taller", "nombre": "Taller mecánico / automoción", "canal": "destino",
        "cats": ["automocion"], "atraccion": 1.1, "ticket": 145.0, "conversion": 0.9,
        "m2": 180, "personal": 2, "captura": 0.002, "horario": [8, 19],
        "nota": "No vive del escaparate sino de la avería: manda el acceso en coche y que se pueda aparcar. "
                "Es la categoría con más locales reales de Talavera (51) que el simulador no sabía probar.",
    },
    {
        "id": "custom", "nombre": "Negocio a medida (tú pones los números)", "canal": "destino",
        "cats": ["otros_comercio"], "atraccion": 2.0, "ticket": 20.0, "conversion": 0.5,
        "m2": 90, "personal": 2, "captura": 0.01, "horario": [9, 20],
        "nota": "Ajusta atracción, ticket, conversión, metros y personal y prueba lo que quieras.",
    },
]

COSTS = {
    "personal_mes": 1650.0,      # coste empresa por persona y mes (supuesto)
    "otros_m2_mes": 3.2,         # suministros, seguro, mantenimiento por m²
    "otros_fijo_mes": 320.0,     # gestoría, tasas, software
    "dias_mes": 26,              # días de apertura equivalentes al mes
    "variables_pct": 0.08,       # suministros variables, comisiones, mermas (% de ingresos)
    "ingresos_por_persona": 9000,  # a partir de aquí hace falta otra persona
    "margen_defecto": 0.45,
}

MARGEN = {
    "cafeteria": 0.68, "restaurante": 0.62, "panaderia": 0.35, "super_proximidad": 0.24,
    "gourmet": 0.42, "consultoria": 0.68, "peluqueria": 0.62, "farmacia": 0.30,
    "moda": 0.50, "floristeria": 0.45, "libreria": 0.32, "gimnasio": 0.70,
    "coworking": 0.65, "ceramica": 0.50, "heladeria": 0.65, "ferreteria": 0.32,
    "dental": 0.65, "academia": 0.55, "optica": 0.60, "mascotas": 0.38, "copas": 0.70,
    "taller": 0.45,
    "custom": 0.45,
}
