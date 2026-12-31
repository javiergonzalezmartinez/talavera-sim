"""Un local en alquiler, con nombre y apellidos: qué negocio le va y qué queda al mes.

Cruza cada anuncio real de local (docs/alquiler.js) con el motor del simulador:

· el alquiler que pide el anuncio (€/m² de ese local, no la media de la calle),
· los metros que tiene de verdad,
· el paso peatonal que el modelo calcula en su calle,
· y el mejor negocio para esa calle, probado con los 22 tipos.

Salida: docs/locales.js, con una fila por anuncio y lo que dejaría cada tipo en él.
La app lo pinta en la pestaña «Locales».
"""
from __future__ import annotations

import json
import statistics

from talavera_sim import catalog as cat_mod
from talavera_sim import competencia
from talavera_sim import datos
from talavera_sim import negocio as neg
from talavera_sim.dataset import cargar
from talavera_sim.mercado import Mercado
from talavera_sim.recomendador import captaciones

SALIDA = "docs/locales.js"


def leer_json_js(ruta: str, marca: str) -> dict:
    with open(ruta, encoding="utf-8") as fh:
        crudo = fh.read()
    return json.loads(crudo.split(marca, 1)[1].rstrip(";\n"))


def elige(pruebas: list[dict]) -> tuple[dict, dict | None]:
    """El negocio que deja más de los que caben en el local y no piden licencia.

    Devuelve también la farmacia aparte: dejaría más en casi todos los locales, pero no se
    puede abrir donde uno quiere, así que no puede ser la recomendación.
    """
    pruebas = sorted(pruebas, key=lambda r: -r["p50"])
    caben = [r for r in pruebas if r["cabe"] and not r["licencia"]]
    mejor = caben[0] if caben else None
    con_licencia = next((r for r in pruebas if r["licencia"]), None)
    return mejor, con_licencia


def main() -> None:
    city = cargar()
    city.run()
    mercado = Mercado(city)
    cap = {c["calle"]: c for c in captaciones(city)}
    with open("datos/catastro.json", encoding="utf-8") as fh:
        catastro = {c["calle"]: c for c in json.load(fh)["calles"]}
    alq = leer_json_js("docs/alquiler.js", "window.ALQUILER=")
    barrios = {b.lower() for b in alq.get("resumen", {}).get("barrios", [])}

    tipos = [t for t in cat_mod.CATALOG if t["id"] != "custom"]
    por_id = {t["id"]: t for t in tipos}
    filas, fuera = [], []
    for idx, loc in enumerate(alq["locales"]):
        calle = loc.get("calle_modelo")
        # algunos anuncios llegan con el barrio en el sitio de la calle: se dice tal cual
        nombre, barrio = loc["calle"], loc.get("barrio") or ""
        if nombre.lower() in barrios:
            barrio, nombre = nombre, None
        base = {"i": idx, "calle": nombre, "numero": loc.get("numero"), "precio": loc["precio"],
                "m2": loc["m2"], "eur_m2": loc["eur_m2"], "barrio": barrio,
                "pie_de_calle": bool(loc.get("pie_de_calle"))}
        if not calle or calle not in cap:
            fuera.append(base)
            continue
        c = cap[calle]
        fila = dict(base, calle_modelo=calle, peatones=c["peatones"], pob_10=c["pob_10"],
                    tipo_calle=c["tipo"])
        cat = catastro.get(calle)
        if cat:
            fila.update({"locales_calle": cat["locales"], "m2_medio_calle": cat["m2"]})
        pruebas = []
        for t in tipos:
            if t["canal"] == "b2b":
                ventas = neg.ventas_b2b(t)
            else:
                ventas = mercado.ventas(t, c["x"], c["y"], c["peatones"]) / 12.0 + neg.ventas_eventos(t)
            dentro = neg.cuenta(t, ventas, c["peatones"], True, m2=loc["m2"], rent_m2=loc["eur_m2"])
            nomina = neg.cuenta(t, ventas, c["peatones"], False, m2=loc["m2"], rent_m2=loc["eur_m2"])
            pruebas.append({"id": t["id"], "tipo": t["nombre"],
                            "p50": dentro["p50"], "p10": dentro["p10"],
                            "p50_nomina": nomina["p50"], "p10_nomina": nomina["p10"],
                            # un negocio no cabe en un local de menos de la mitad de su tamano
                            # tipico: ese formato no existe tan pequeno
                            "cabe": loc["m2"] >= 0.5 * t["m2"],
                            # la farmacia no se abre donde uno quiere: hace falta licencia
                            "licencia": t["id"] == "farmacia",
                            "clientes": None if t["canal"] == "b2b"
                            else round(neg.clientes_dia(t, ventas), 1)})
        mejor, con_licencia = elige(pruebas)
        # lo que ya hay de ese mismo tipo: cuántos en su calle y dónde está el más cercano
        ya_hay = competencia.en_la_calle(por_id[mejor["id"]], city, c["x"], c["y"], calle) if mejor else None
        fila.update({"mejor": mejor, "ya_hay": ya_hay, "tipos": pruebas,
                     "descartados": sum(1 for r in pruebas if not r["cabe"]),
                     "licencia": con_licencia})
        filas.append(fila)

    filas.sort(key=lambda f: (f["mejor"] is None, -(f["mejor"]["p50"] if f["mejor"] else 0)))
    resumen = {
        "anuncios": len(alq["locales"]), "colocados": len(filas), "fuera": len(fuera),
        "sin_negocio": sum(1 for f in filas if f["mejor"] is None),
        "sueldo": sum(1 for f in filas if f["mejor"] and f["mejor"]["p50"] >= datos.SMI_MES),
        "pierde": sum(1 for f in filas if f["mejor"] and f["mejor"]["p50"] < 0),
        "mediana_p50": round(statistics.median(f["mejor"]["p50"] for f in filas if f["mejor"])) if filas else None,
        "mediana_eur_m2": round(statistics.median(f["eur_m2"] for f in filas), 2) if filas else None,
        "smi_mes": datos.SMI_MES,
    }
    datos_ = {"filas": filas, "fuera": fuera, "resumen": resumen, "fuente": alq.get("fuente"),
              "fecha": alq.get("fecha")}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("window.LOCALES=")
        json.dump(datos_, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(json.dumps(resumen, ensure_ascii=False))
    for f in filas[:12]:
        quien = f["mejor"]["tipo"][:26] if f["mejor"] else "(no cabe ninguno)"
        cuanto = f["mejor"]["p50"] if f["mejor"] else 0
        print(f"  {f['calle'][:30]:30s} {f['m2']:>4} m2 {f['precio']:>5} EUR {f['eur_m2']:>5} EUR/m2  "
              f"{quien:26s} {cuanto:>7} EUR")


if __name__ == "__main__":
    main()
