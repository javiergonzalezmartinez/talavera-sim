"""Tornado a nivel de modelo: qué supuesto mueve más la ciudad entera.

Cada variante reejecuta el modelo completo y se compara con la base.
Uso: python3 build_sensibilidad.py [variante ...]
"""
from __future__ import annotations

import json
import os
import sys
import time

from talavera_sim import economics as eco
from talavera_sim.dataset import cargar

SALIDA = "docs/sensibilidad.json"


def corre(cambios: dict) -> dict:
    beta_original = dict(eco.BETA)
    ocupacion_original = eco.ASSUMPTIONS["employment_rate"]
    rates = dict(eco.TRIP_RATES)
    try:
        if "beta" in cambios:
            for k in eco.BETA:
                eco.BETA[k] = beta_original[k] * cambios["beta"]
        if "tasa" in cambios:
            rates = {k: v * cambios["tasa"] for k, v in rates.items()}
        if "ocupacion" in cambios:
            eco.ASSUMPTIONS["employment_rate"] = cambios["ocupacion"]
            rates["trabajo"] = rates["trabajo"] * cambios["ocupacion"] / ocupacion_original
        city = cargar()
        city.run(rates=rates)
        calles = {r["name"]: r["footfall"] for r in city.street_table()[:40]}
        return {
            "pases": sum(city.seg_daily.values()),
            "visitas": sum(b.visits for b in city.businesses),
            "facturacion": sum(city.ventas_ano(b) for b in city.businesses),
            "calles": calles,
        }
    finally:
        eco.BETA.clear()
        eco.BETA.update(beta_original)
        eco.ASSUMPTIONS["employment_rate"] = ocupacion_original


VARIANTES = {
    "base": {},
    "beta_baja": {"beta": 0.7},
    "beta_alta": {"beta": 1.3},
    "tasa_baja": {"tasa": 0.8},
    "tasa_alta": {"tasa": 1.2},
    "ocupacion_baja": {"ocupacion": 0.33},
    "ocupacion_alta": {"ocupacion": 0.43},
}


def main(pedidas: list[str] | None = None) -> None:
    datos = {}
    if os.path.exists(SALIDA):
        datos = json.load(open(SALIDA, encoding="utf-8"))
    for nombre in (pedidas or VARIANTES):
        t = time.time()
        datos[nombre] = corre(VARIANTES[nombre])
        print(f"  {nombre} en {time.time()-t:.0f}s")
    json.dump(datos, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False)
    with open(SALIDA.replace(".json", ".js"), "w", encoding="utf-8") as fh:
        fh.write("window.SENS=" + json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + ";\n")
    if "base" in datos:
        base = datos["base"]
        filas = []
        for nombre, v in datos.items():
            if nombre == "base":
                continue
            filas.append({
                "variante": nombre,
                "pases_pct": round((v["pases"] - base["pases"]) / base["pases"] * 100, 1),
                "visitas_pct": round((v["visitas"] - base["visitas"]) / base["visitas"] * 100, 1),
                "facturacion_pct": round((v["facturacion"] - base["facturacion"]) / base["facturacion"] * 100, 1),
            })
        filas.sort(key=lambda f: -abs(f["pases_pct"]))
        print(json.dumps(filas, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:] or None)
