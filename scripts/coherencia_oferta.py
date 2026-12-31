"""Comprueba que la demanda que el modelo le da a cada tipo cuadre con la oferta que hay de verdad.

Para cada tipo del catálogo se compara lo que el modelo reparte (la masa de gasto que le asigna en toda la
ciudad) con lo que venden los locales que ya existen según el INE (locales del sector × facturación media).
Si el cociente es 1, el modelo está en paz con la ciudad; si es 3, le está dando al tipo tres veces más
gasto del que hoy factura el sector entero.

Solo vale para los tipos que se corresponden uno a uno con una actividad del INE. Los que comparten sector
(heladería, restaurante, cafetería y copas viven todos de la hostelería) no se pueden comparar así, porque
cada uno declara los mismos locales del sector.

Uso:  PYTHONPATH=. python3 scripts/coherencia_oferta.py
"""
from __future__ import annotations

import json

#: Un tipo es comparable solo si ninguna otra ficha del catálogo comparte su actividad del INE: si dos
#: tipos se reparten la misma actividad, cada uno declara todos los locales del sector y el cociente miente.



def main() -> None:
    crudo = open("docs/data.js", encoding="utf-8").read()
    D = json.loads(crudo.split("window.DATA=", 1)[1].rstrip().rstrip(";"))
    tipos = D["mercado"]["tipos"]
    actividad = {}
    for t in D["catalogo"]:
        a = (t.get("real") or {}).get("actividad")
        if a:
            actividad[a] = actividad.get(a, 0) + 1
    filas = []
    for t in D["catalogo"]:
        m, r = tipos.get(t["id"]), t.get("real") or {}
        if not m or not r.get("ventas_local") or not r.get("locales_talavera"):
            continue
        oferta = r["locales_talavera"] * r["ventas_local"]
        filas.append({"tipo": t["id"], "demanda": m["total"], "locales": r["locales_talavera"],
                      "ventas_local": r["ventas_local"], "oferta": oferta,
                      "cociente": round(m["total"] / oferta, 2),
                      "uno_a_uno": actividad.get(r["actividad"], 0) == 1})
    filas.sort(key=lambda f: -f["cociente"])
    datos = {"fuente": "masa de gasto del modelo frente a locales y facturación del INE",
             "fecha": "2026-12-31", "tipos": filas}
    with open("datos/oferta_demanda.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)

    print(f"{'tipo':20s}{'demanda M€':>11s}{'locales':>8s}{'oferta M€':>10s}{'cociente':>9s}")
    for f in filas:
        print(f"{f['tipo']:20s}{f['demanda'] / 1e6:11.2f}{f['locales']:8d}{f['oferta'] / 1e6:10.2f}"
              f"{f['cociente']:9.2f}{'' if f['uno_a_uno'] else '  (sector compartido)'}")
    uno = [f["cociente"] for f in filas if f["uno_a_uno"]]
    print(f"\ntipos con actividad propia: {len(uno)} · cociente entre {min(uno):.2f} y {max(uno):.2f} "
          f"· mediana {sorted(uno)[len(uno) // 2]:.2f}")


if __name__ == "__main__":
    main()
