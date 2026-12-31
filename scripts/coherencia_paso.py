"""Comprueba que el paso peatonal que calcula el modelo sea creíble en conjunto.

No hay aforos públicos de peatones en Talavera: el PMUS solo trae aforos de coches (Anexo 2.1) y los datos
de móviles del MITMA van por distrito, no por calle. Lo que sí se puede comprobar es el agregado: cuántos
kilómetros anda al día cada vecino según el modelo. En una ciudad española de este tamaño salen entre 1,5 y
3 km por persona y día; si el simulador diera 10, estaría inventando gente.

Uso:  PYTHONPATH=. python3 scripts/coherencia_paso.py
"""
from __future__ import annotations

import json


def main() -> None:
    crudo = open("docs/data.js", encoding="utf-8").read()
    D = json.loads(crudo.split("window.DATA=", 1)[1].rstrip().rstrip(";"))
    m = D["meta"]
    largo = sum(s["length_m"] for s in D["streets"])
    tramos = len(D["seg"])
    pases = m["viajes_peatones_dia"]
    tramo_medio = largo / tramos
    km = pases * tramo_medio / 1000
    datos = {
        "fuente": "el propio modelo: pases peatonales por tramo y largo de cada tramo",
        "fecha": "2026-12-31",
        "poblacion": m["poblacion"], "tramos": tramos, "largo_total_km": round(largo / 1000, 1),
        "tramo_medio_m": round(tramo_medio, 1), "pases_dia": pases,
        "pases_por_vecino": round(pases / m["poblacion"], 1),
        "km_dia": round(km), "km_por_vecino": round(km / m["poblacion"], 2),
        "pases_por_tramo": round(pases / tramos),
        "contraste": "sin aforos públicos de peatones en Talavera; se comprueba el agregado",
    }
    with open("datos/paso_coherencia.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
    print(f"{tramos} tramos, {largo / 1000:.1f} km de calle, tramo medio {tramo_medio:.1f} m")
    print(f"{pases:,} pases/día = {km:,.0f} km andados = {km / m['poblacion']:.2f} km por vecino y día"
          .replace(",", "."))
    print(f"{pases / tramos:.0f} pases por tramo y día de media")


if __name__ == "__main__":
    main()
