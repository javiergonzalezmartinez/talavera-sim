"""Quién se mueve por Talavera y a qué hora, medido con móviles (Ministerio de Transportes).

Uso:  pip install duckdb && python3 scripts/movilidad.py [viajes_talavera.parquet]

El Ministerio publica cada viaje de más de 500 m entre distritos, por hora y motivo. Se usa una copia
pública de 28 días de 2024: una semana de enero, abril, julio y octubre, sin festivos. Leerla entera lleva
unos minutos; si se pasa un fichero ya filtrado, se salta la descarga. Escribe ``datos/movilidad.json``.
Basado en datos abiertos MITMA (https://movilidad-opendata.mitma.es).
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import urllib.request

COPIA = "https://huggingface.co/datasets/PGSCOM/mitma-movilidad/resolve/main/"
VIAJES = COPIA + "estudios_basicos/por-distritos/viajes/viajes_distritos.parquet"
NOMBRES = COPIA + "zonificacion/zonificacion_distritos/nombres_distritos.csv"
MUNICIPIO = "45165"
OCIO = "ad IN ('frecuente', 'no_frecuente')"      # ni a trabajar o estudiar ni a volver a casa
DIAS = {"laborable": "d BETWEEN 1 AND 5", "sabado": "d = 6", "domingo": "d = 0"}


def filtra(c, destino: str) -> None:
    c.execute("INSTALL httpfs; LOAD httpfs; SET http_retries = 8")
    c.execute(f"""COPY (SELECT fecha, periodo, origen, destino, actividad_origen ao, actividad_destino ad, sum(viajes) v
                  FROM read_parquet('{VIAJES}') WHERE destino LIKE '{MUNICIPIO}%' OR origen LIKE '{MUNICIPIO}%'
                  GROUP BY ALL) TO '{destino}' (FORMAT parquet)""")


def main(fichero: str = "raw/viajes_talavera.parquet", nombres: str | None = None) -> None:
    import duckdb
    c = duckdb.connect()
    if not os.path.exists(fichero):
        filtra(c, fichero)
    c.execute(f"""CREATE VIEW t AS SELECT *, origen LIKE '{MUNICIPIO}%' og, destino LIKE '{MUNICIPIO}%' de,
                  dayofweek(strptime(CAST(fecha AS VARCHAR), '%Y%m%d')) d FROM '{fichero}'""")

    def media(que: str, dia: str) -> float:
        n = c.execute(f"SELECT count(DISTINCT fecha) FROM t WHERE {DIAS[dia]}").fetchone()[0]
        return (c.execute(f"SELECT sum(v) FROM t WHERE {que} AND {DIAS[dia]}").fetchone()[0] or 0) / n
    dentro = {k: media("og AND de", k) for k in DIAS}
    horas = c.execute(f"SELECT periodo, sum(v) FROM t WHERE og AND de AND {DIAS['laborable']} GROUP BY 1 ORDER BY 1").fetchall()
    total = sum(v for _, v in horas)
    texto = open(nombres, encoding="utf-8").read() if nombres else urllib.request.urlopen(NOMBRES, timeout=60).read().decode()
    nombre = {f[-2]: f[-1].split(" agregacion")[0].split(" distrito")[0] for f in csv.reader(io.StringIO(texto), delimiter="|")}
    vienen = f"de AND NOT og AND ao = 'casa' AND {OCIO}"
    origen = c.execute(f"""SELECT origen, sum(v) / 20 FROM t WHERE {vienen} AND {DIAS['laborable']}
                           GROUP BY 1 ORDER BY 2 DESC LIMIT 12""").fetchall()
    llegan = dict(c.execute(f"SELECT destino, sum(v) / 20 FROM t WHERE de AND {OCIO} AND {DIAS['laborable']} GROUP BY 1").fetchall())
    salida = {
        "dias": c.execute("SELECT count(DISTINCT fecha) FROM t").fetchone()[0], "ano": 2024,
        "dentro": {k: round(v) for k, v in dentro.items()},
        "finde": {k: round(dentro[k] / dentro["laborable"], 3) for k in ("sabado", "domingo")},
        "horas": [round(100 * v / total, 2) for _, v in horas],
        "vienen": {k: round(media(vienen, k)) for k in DIAS},
        "peso_fuera": round(media(f"de AND NOT og AND {OCIO}", "laborable") / media(f"de AND {OCIO}", "laborable"), 3),
        "origenes": [{"zona": nombre.get(o, o), "agregada": o.endswith("_AM"), "vienen": round(v)} for o, v in origen],
        "distritos": {k[-2:]: round(v / sum(llegan.values()), 3) for k, v in sorted(llegan.items())}}
    with open("datos/movilidad.json", "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)
    print(salida)


if __name__ == "__main__":
    main(*sys.argv[1:])
