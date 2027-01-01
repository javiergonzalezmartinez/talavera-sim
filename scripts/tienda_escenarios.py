"""Qué le pasa a cada calle si cambia la ciudad: escribe ``docs/tienda/js/escenarios.js``.

Uso:  python scripts/tienda_escenarios.py     (un par de minutos con cuatro procesadores)

Repite la simulación de la ciudad con un cambio cada vez y guarda el paso de cada calle antes y después.
El 18 % de tirón de una calle peatonal es un supuesto del simulador, no una medida.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from talavera_sim import analytics as an, economics as eco  # noqa: E402
from talavera_sim.dataset import cargar  # noqa: E402

SALIDA = "docs/tienda/js/escenarios.js"
PLAZA = ["Plaza del Reloj", "Calle Corredera del Cristo", "Calle de San Francisco", "Calle Carnicerías", "Calle Sol"]


def lee(f: str) -> dict:
    t = open(f"docs/{f}", encoding="utf-8").read()
    return json.loads(t[t.index("=") + 1:].strip().rstrip(";"))


def abre(c, n: int, nombre: str, cat: str, sector: str, x: float, y: float, gente: float, calle: str) -> None:
    b = eco.Business(id=f"nuevo-{n}", name=nombre, category=cat, osm_kind="shop", osm_value=cat, lat=0, lon=0,
                     x=x, y=y, employees=float(gente), sector=sector)
    b.street = calle
    c.businesses.append(b)
    an._zone_at(c, x, y).businesses.append(len(c.businesses) - 1)


def empleos(c) -> None:
    for z in c.zones.values():
        z.jobs = sum(c.businesses[i].employees for i in z.businesses)


def peatonal(calles):
    def f(c):
        for b in c.businesses:
            if b.street in calles:
                b.employees *= 1.18
    return f


def supermercado(calle: str, gente: float):
    def f(c):
        x, y = SITIO[calle]
        abre(c, 0, "Supermercado nuevo", "supermercado", "supermercado", x, y, gente, calle)
        empleos(c)
    return f


def llenos(c) -> None:
    for i, f in enumerate(VACIOS):
        abre(c, i, f["t"], f["cat"], f["sector"], f["x"], f["y"], f["gente"], f["calle"])
    empleos(c)


def barrio(x, y, n):
    def f(c):
        an._zone_at(c, x, y).residents += n
    return f


D, AV, LO = lee("data.js"), lee("avanzado.js"), lee("locales.js")
SITIO = {c["calle"]: (c["x"], c["y"]) for c in AV["captacion"]}
TIPO = {t["id"]: t for t in D["catalogo"]}
VACIOS = []
for fila in LO["filas"]:
    # el negocio de la calle que más dejaría; se van turnando los tres mejores para no abrir treinta iguales
    buenos = sorted((t for t in fila["tipos"] if not t["licencia"] and t["cabe"] and t["p50"] > 0
                     and TIPO[t["id"]].get("compite")), key=lambda t: -t["p50"])[:4]
    if fila["calle_modelo"] not in SITIO or not buenos:
        continue
    t = TIPO[buenos[len(VACIOS) % len(buenos)]["id"]]
    clave = max(t["compite"].items(), key=lambda kv: kv[1])[0].split(":")[0]
    x, y = SITIO[fila["calle_modelo"]]
    VACIOS.append({"t": t["nombre"], "cat": t["cats"][0], "sector": clave, "x": x, "y": y, "gente": t["personal"],
                   "calle": fila["calle_modelo"]})

CASOS = [
    ("peatonal", "Hacer peatonal la plaza y sus calles", "Plaza del Reloj, Corredera del Cristo, San Francisco, Carnicerías y Sol. Se supone que sus locales atraen un 18 % más.", peatonal(PLAZA)),
    ("super", "Abrir un supermercado grande junto a la plaza", "Con 30 personas trabajando, en la Corredera del Cristo.", supermercado("Calle Corredera del Cristo", 30)),
    ("superfuera", "Abrir ese supermercado en las afueras", "Con 30 personas trabajando, en la avenida de Portugal.", supermercado("Avenida de Portugal", 30)),
    ("llenos", "Llenar los locales que se alquilan", f"Los {len(VACIOS)} locales anunciados que se han podido situar, cada uno con uno de los negocios que mejor le van.", llenos),
    ("barrio", "Un barrio nuevo de 5.000 vecinos", "Al norte de la ciudad.", barrio(200.0, 2300.0, 5000)),
    ("vecinos", "1.000 vecinos más en el casco antiguo", "Rehabilitando casas vacías alrededor de la plaza.", barrio(-33.0, -333.0, 1000)),
]


def corre(i):
    c = cargar()
    if i >= 0:
        CASOS[i][3](c)
    c.run()
    gasto = {}
    for b in c.businesses:
        gasto[b.street or ""] = gasto.get(b.street or "", 0) + c.ventas_ano(b)
    return {r["name"]: r["footfall"] for r in c.street_table()}, gasto, an.totals(c)


def main() -> None:
    faltan = [c for c in PLAZA if c not in SITIO]
    assert not faltan, faltan
    with mp.Pool(min(4, os.cpu_count() or 1)) as p:
        base, *otros = p.map(corre, range(-1, len(CASOS)), chunksize=1)
    calles = sorted(c for c, v in base[0].items() if v >= 300)
    sal = {"generado": D["meta"]["generado"], "calles": calles, "antes": [round(base[0][c]) for c in calles],
           "ventas": [round(base[1].get(c, 0)) for c in calles], "casos": []}
    for (k, n, t, _), (paso, gasto, tot) in zip(CASOS, otros):
        sal["casos"].append({"id": k, "n": n, "t": t, "paso": [round(paso.get(c, 0)) for c in calles],
                             "ventas": [round(gasto.get(c, 0)) for c in calles],
                             "total": {q: round(100 * (tot[q] / base[2][q] - 1), 2) for q in ("pases", "visitas", "facturacion")}})
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("// Lo escribe scripts/tienda_escenarios.py con el simulador de la ciudad. No se toca a mano.\n(function (r, v) { if (typeof module === \"object\" && module.exports) module.exports = v; else r.TIENDA_ESCENARIOS = v; })(typeof self !== \"undefined\" ? self : this, ")
        json.dump(sal, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(");\n")
    print(len(calles), "calles,", round(os.path.getsize(SALIDA) / 1024), "KB")


if __name__ == "__main__":
    main()
