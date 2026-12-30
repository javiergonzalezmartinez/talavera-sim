"""¿Aguanta el ranking si cambian los supuestos?

Reejecuta el modelo con los viajes a pie un 20% por debajo y por encima y
comprueba cuántas de las mejores combinaciones siguen estándolo.
"""
from __future__ import annotations

import json
import sys

from talavera_sim import economics as eco
from talavera_sim.model import City
import build_avanzado as av

SALIDA = "docs/robustez.json"
VARIANTES = {"baja": 0.8, "base": 1.0, "alta": 1.2}


def corre(escala: float) -> list[dict]:
    city = City(av.RAW)
    rates = {k: v * escala for k, v in eco.TRIP_RATES.items()}
    city.run(rates=rates)
    return av.recomendador(city, max_calles=133)


def main(nombres: list[str] | None = None) -> None:
    try:
        datos = json.load(open(SALIDA, encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    for nombre in (nombres or VARIANTES):
        rec = corre(VARIANTES[nombre])
        datos[nombre] = [{"tipo": r["tipo"], "calle": r["calle"], "p10": r["p10"],
                          "p50": r["p50"], "inversion": r["inversion"]} for r in rec[:40]]
        print(f"  {nombre}: {len(datos[nombre])} combinaciones, mejor P10 {datos[nombre][0]['p10']}")

    if "base" in datos:
        base = datos["base"][:20]
        claves = [f"{r['tipo']} · {r['calle']}" for r in base]
        estables = []
        for clave in claves:
            apariciones = sum(
                1 for k, v in datos.items()
                if k != "resumen" and any(f"{r['tipo']} · {r['calle']}" == clave for r in v[:20]))
            estables.append({"combinacion": clave, "variantes_top20": apariciones})
        datos["resumen"] = {
            "variantes": [k for k in datos if k != "resumen"],
            "estables_en_todas": sum(1 for e in estables if e["variantes_top20"] == len([k for k in datos if k != "resumen"])),
            "detalle": estables,
        }
        print(f"  {datos['resumen']['estables_en_todas']} de 20 siguen en el top-20 en todas las variantes")
    json.dump(datos, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
