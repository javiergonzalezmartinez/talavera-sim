"""Un negocio en venta: lo que piden por el traspaso y lo que tarda en devolvértelo.

Cruza cada anuncio real de traspaso (``raw/traspasos/anuncios.json``, copiado de idealista) con el
motor del simulador. A diferencia de un local en alquiler, aquí el negocio ya existe y ya se sabe
cuál es: no hay que buscar el mejor, hay que ver si lo que piden por él se recupera.

Por eso el número que ordena la tabla no es el precio ni lo que deja, sino **el plazo**: los meses
que tarda lo que deja al mes en devolver el traspaso.

Salida: docs/traspasos.js, con una fila por anuncio.
"""
from __future__ import annotations

import json

from talavera_sim import catalog as cat_mod
from talavera_sim import datos
from talavera_sim import negocio as neg
from talavera_sim.dataset import cargar
from talavera_sim.mercado import Mercado
from talavera_sim.recomendador import captaciones

from scripts import alquiler as alq

ENTRADA = "raw/traspasos/anuncios.json"
SALIDA = "docs/traspasos.js"

#: Qué negocio del catálogo es cada tipo de anuncio. ``None``: no hay equivalente y se dice.
EQUIVALENTE = {
    "cafeteria": "cafeteria",
    "bar": "restaurante",          # el anuncio vende restaurante y espacio de eventos, no un bar de barrio
    "restaurante": "restaurante",
    "carniceria": None,            # el catálogo no tiene carnicería y no se inventa una
}


def plazo(precio: float, al_mes: float) -> float | None:
    """Meses que tarda lo que deja al mes en devolver el traspaso. ``None`` si no deja nada."""
    if not al_mes or al_mes <= 0:
        return None
    return precio / al_mes


def main() -> None:
    city = cargar()
    city.run()
    mercado = Mercado(city)
    cap = {c["calle"]: c for c in captaciones(city)}
    tipos = {t["id"]: t for t in cat_mod.CATALOG}
    with open(ENTRADA, encoding="utf-8") as fh:
        crudo = json.load(fh)

    # la calle del anuncio se lleva al callejero con el mismo emparejador que los alquileres
    colocados = alq.geolocalizar([{"calle": a["calle"]} for a in crudo["anuncios"]])

    filas, fuera = [], []
    for idx, a in enumerate(crudo["anuncios"]):
        base = {"i": idx, "rotulo": a["rotulo"], "calle": a["calle"], "numero": a.get("numero"),
                "barrio": a.get("barrio") or "", "precio": a["precio"], "precio_antes": a.get("precio_antes"),
                "canon": a["canon"], "m2": a["m2"], "nota": a.get("nota") or "",
                "exacta": bool(a.get("ubicacion_exacta")), "id": a["id"]}
        tipo_id = EQUIVALENTE.get(a["tipo"])
        calle_modelo = colocados[idx]["calle_modelo"]
        c = cap.get(calle_modelo) if calle_modelo else None
        if not c or not tipo_id:
            base["motivo"] = ("su calle no está en el callejero del modelo" if not c
                              else "no hay un negocio equivalente en el catálogo")
            fuera.append(base)
            continue
        t = tipos[tipo_id]
        if t["canal"] == "b2b":
            ventas = neg.ventas_b2b(t)
        else:
            ventas = mercado.ventas(t, c["x"], c["y"], c["peatones"]) / 12.0 + neg.ventas_eventos(t)
        dentro = neg.cuenta(t, ventas, c["peatones"], True, m2=a["m2"], rent_m2=a["canon"] / a["m2"])
        nomina = neg.cuenta(t, ventas, c["peatones"], False, m2=a["m2"], rent_m2=a["canon"] / a["m2"])
        fila = dict(base, calle_modelo=calle_modelo, tipo=tipo_id, tipo_nombre=t["nombre"], peatones=c["peatones"],
                    p50=dentro["p50"], p10=dentro["p10"], p50_nomina=nomina["p50"], p10_nomina=nomina["p10"],
                    plazo=plazo(a["precio"], dentro["p50"]),
                    plazo_nomina=plazo(a["precio"], nomina["p50"]),
                    montar=dentro["inversion"])
        filas.append(fila)

    # los que se pueden valorar, por plazo: primero lo que antes se paga solo
    filas.sort(key=lambda f: (f["plazo"] is None, f["plazo"] or 0))
    resumen = {
        "anuncios": len(crudo["anuncios"]), "valorables": len(filas), "fuera": len(fuera),
        "sin_devolver": sum(1 for f in filas if f["plazo"] is None),
        "mediana_plazo": sorted(f["plazo"] for f in filas if f["plazo"])[len([f for f in filas if f["plazo"]]) // 2]
        if any(f["plazo"] for f in filas) else None,
        "mediana_precio": sorted(f["precio"] for f in filas)[len(filas) // 2] if filas else None,
    }
    datos_ = {"filas": filas, "fuera": fuera, "resumen": resumen, "fuente": crudo.get("fuente"),
              "fecha": crudo.get("capturado"), "url": crudo.get("url"), "nota": crudo.get("nota"),
              "descartados": crudo.get("descartados") or []}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("window.TRASPASOS=")
        json.dump(datos_, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(json.dumps(resumen, ensure_ascii=False))
    for f in filas:
        p = f"{f['plazo']:.0f} meses" if f["plazo"] else "no se devuelve"
        print(f"  {f['rotulo'][:22]:23s} {f['calle'][:24]:25s} {f['precio']:>7} EUR  "
              f"canon {f['canon']:>4}  {f['m2']:>4} m2  deja {f['p50']:>7}  -> {p}")
    for f in fuera:
        print(f"  fuera: {f['rotulo']} en {f['calle']}: {f['motivo']}")


if __name__ == "__main__":
    main()
