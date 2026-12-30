"""Captación de cada calle y ranking de negocio × calle.

Genera docs/avanzado.js con:
· captacion: población a 5, 10 y 15 minutos andando desde cada calle
· recomendador: las mejores calles de cada negocio, ordenadas por lo que queda en un año malo,
  con todo el personal contratado y con el dueño dentro
· resumen por tipo: en cuántas calles gana, en cuántas da un sueldo y en cuántas aguanta un mal año
"""
from __future__ import annotations

import json
import statistics

from talavera_sim import catalog as cat_mod
from talavera_sim import datos
from talavera_sim.dataset import cargar
from talavera_sim.mercado import Mercado
from talavera_sim.recomendador import captaciones, mejores_por_tipo, recomendador

SALIDA = "docs/avanzado.js"
POR_TIPO = 10


def resumen_por_tipo(rec: list[dict], dentro: list[dict]) -> list[dict]:
    """Una fila por negocio: qué pasa en la calle media, en la mejor y en cuántas salen las cuentas."""
    out = []
    for t in cat_mod.CATALOG:
        a = [r for r in rec if r["id"] == t["id"]]
        b = [r for r in dentro if r["id"] == t["id"]]
        if not a:
            continue
        mejor, mejor_d = max(a, key=lambda r: r["p50"]), max(b, key=lambda r: r["p50"])
        out.append({
            "id": t["id"], "tipo": t["nombre"], "probadas": len(a),
            "gana": sum(r["p50"] > 0 for r in a), "aguanta": sum(r["p10"] > 0 for r in a),
            "gana_dentro": sum(r["p50"] > 0 for r in b), "aguanta_dentro": sum(r["p10"] > 0 for r in b),
            "sueldo_dentro": sum(r["p50"] >= datos.SMI_MES for r in b),
            "p50_medio": round(statistics.median(r["p50"] for r in a)),
            "p50_medio_dentro": round(statistics.median(r["p50"] for r in b)),
            "mejor": {k: mejor[k] for k in ("calle", "p50", "p10")},
            "mejor_dentro": {k: mejor_d[k] for k in ("calle", "p50", "p10")},
            "inversion": round(statistics.median(r["inversion"] for r in a)),
        })
    out.sort(key=lambda f: -f["p50_medio_dentro"])
    return out


def main() -> None:
    city = cargar()
    city.run()
    mercado = Mercado(city)
    cap = captaciones(city)
    rec = recomendador(city, mercado=mercado)
    dentro = recomendador(city, dentro=True, mercado=mercado)
    tipos = resumen_por_tipo(rec, dentro)
    datos_ = {
        "tipos": tipos,
        "captacion": cap,
        "recomendador": mejores_por_tipo(rec, POR_TIPO),
        "recomendador_dentro": mejores_por_tipo(dentro, POR_TIPO),
        "resumen": {
            "calles": len({r["calle"] for r in rec}), "combinaciones": len(rec),
            "gana": sum(t["gana"] for t in tipos), "aguanta": sum(t["aguanta"] for t in tipos),
            "gana_dentro": sum(t["gana_dentro"] for t in tipos),
            "sueldo_dentro": sum(t["sueldo_dentro"] for t in tipos),
            "aguanta_dentro": sum(t["aguanta_dentro"] for t in tipos),
            "tipos_sueldo": sum(t["sueldo_dentro"] > 0 for t in tipos),
            "tipos_aguantan": sum(t["aguanta"] > 0 for t in tipos),
            "tipos_aguantan_dentro": sum(t["aguanta_dentro"] > 0 for t in tipos),
            "mediana_poblacion_10min": round(statistics.median(c["pob_10"] for c in cap)),
        },
        "fecha": "2026-12-30",
    }
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("window.AVANZADO=")
        json.dump(datos_, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(json.dumps(datos_["resumen"], ensure_ascii=False))
    for t in tipos:
        print(f"  {t['tipo'][:34]:34s} media {t['p50_medio']:>6} / dentro {t['p50_medio_dentro']:>6}  "
              f"gana {t['gana']:>3}/{t['gana_dentro']:>3}  sueldo {t['sueldo_dentro']:>3}  aguanta {t['aguanta']:>3}/"
              f"{t['aguanta_dentro']:>3}  {t['mejor_dentro']['calle'][:26]}")


if __name__ == "__main__":
    main()
