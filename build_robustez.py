"""¿Aguanta el ranking si cambian los supuestos?

Los datos del INE no se tocan. Se mueven los supuestos que no tienen fuente (hasta dónde camina el
cliente, cuánto ayuda el paso, cuánta gente va en coche, cómo de grandes son las cadenas) y se mira si las mejores calles de cada
negocio siguen siéndolo y si los que daban un sueldo lo siguen dando.
"""
from __future__ import annotations

import json
import statistics

from talavera_sim import catalog as cat_mod
from talavera_sim import datos, locales
from talavera_sim import mercado as mer
from talavera_sim.dataset import cargar
from talavera_sim.recomendador import recomendador

SALIDA = "docs/robustez.json"
TOP = 10
VARIANTES = {
    "base": {}, "caminan_menos": {"beta": 0.7}, "caminan_mas": {"beta": 1.3},
    "paso_mitad": {"paso": 0.5}, "paso_doble": {"paso": 2.0},
    "mas_coche": {"a_pie": 0.30}, "menos_coche": {"a_pie": 0.65},
    "cadenas_mas": {"cadenas": 1.5}, "cadenas_menos": {"cadenas": 0.67},
}


def corre(city, cambios: dict) -> list[dict]:
    """Ranking completo (dueño dentro) con esos supuestos cambiados."""
    betas = {t["id"]: t.get("beta") for t in cat_mod.CATALOG}
    paso, pie = dict(cat_mod.EFECTO_PASO), datos.A_PIE
    plantillas = [b.employees for b in city.businesses]
    try:
        if "cadenas" in cambios:        # las cadenas crecen o encogen y los demás se reparten lo que queda
            for b in city.businesses:
                if locales.es_cadena(b):
                    b.employees *= cambios["cadenas"]
            locales.ajusta_plantillas(city.businesses)
        for t in cat_mod.CATALOG:
            if t.get("beta"):
                t["beta"] *= cambios.get("beta", 1.0)
        for k in paso:
            cat_mod.EFECTO_PASO[k] = paso[k] * cambios.get("paso", 1.0)
        datos.A_PIE = cambios.get("a_pie", pie)
        return recomendador(city, dentro=True, mercado=mer.Mercado(city))
    finally:
        for b, e in zip(city.businesses, plantillas):
            b.employees = e
        for t in cat_mod.CATALOG:
            if t.get("beta"):
                t["beta"] = betas[t["id"]]
        cat_mod.EFECTO_PASO.update(paso)
        datos.A_PIE = pie


def resume(rankings: dict[str, list[dict]]) -> dict:
    sueldo = {k: {(r["id"], r["calle"]) for r in rec if r["p50"] >= datos.SMI_MES} for k, rec in rankings.items()}
    todas = set.intersection(*sueldo.values())
    tipos = []
    for t in cat_mod.CATALOG:
        filas = {k: sorted((r for r in rec if r["id"] == t["id"]), key=lambda r: -r["p50"])
                 for k, rec in rankings.items()}
        if not filas["base"] or filas["base"][0].get("b2b"):
            continue
        tops = {k: {r["calle"] for r in f[:TOP]} for k, f in filas.items()}
        fijas = set.intersection(*tops.values())
        primera = filas["base"][0]["calle"]
        tipos.append({
            "id": t["id"], "tipo": t["nombre"], "fijas": len(fijas), "primera": primera,
            "primera_siempre": sum(f[0]["calle"] == primera for f in filas.values()),
            "sueldo_base": sum(1 for i, _ in sueldo["base"] if i == t["id"]),
            "sueldo_todas": sum(1 for i, _ in todas if i == t["id"]),
            "p50": [min(f[0]["p50"] for f in filas.values()), max(f[0]["p50"] for f in filas.values())],
            # lo más que se deja de ganar al mes por haberse quedado con la mejor calle de la base
            "coste": max(f[0]["p50"] - next(r["p50"] for r in f if r["calle"] == primera) for f in filas.values()),
        })
    tipos.sort(key=lambda f: -f["fijas"])
    return {"variantes": list(rankings), "top": TOP, "tipos": tipos,
            "sueldo": {k: len(v) for k, v in sueldo.items()}, "sueldo_todas": len(todas),
            "coste_mediano": round(statistics.median(f["coste"] for f in tipos)),
            "fijas_media": round(sum(f["fijas"] for f in tipos) / len(tipos), 1)}


def main() -> None:
    city = cargar()
    city.run()
    r = resume({k: corre(city, v) for k, v in VARIANTES.items()})
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(r, fh, ensure_ascii=False)
    with open(SALIDA.replace(".json", ".js"), "w", encoding="utf-8") as fh:
        fh.write("window.ROBUSTEZ=" + json.dumps(r, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"  de las {TOP} mejores calles de cada negocio, {r['fijas_media']} lo son siempre; quedarse con la "
          f"primera cuesta como mucho {r['coste_mediano']} €/mes (mediana); dan un sueldo en todas las "
          f"variantes {r['sueldo_todas']} de {r['sueldo']['base']}")


if __name__ == "__main__":
    main()
