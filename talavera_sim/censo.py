"""Reparte a los vecinos por las celdas de 200 m con el padrón por sección censal.

Los edificios de OpenStreetMap dicen en qué parte de cada sección hay viviendas; el INE dice
cuánta gente vive en la sección, su renta y su edad. Antes solo se usaban los edificios, y como
OSM tiene muchos sin dibujar, algunas secciones salían con el triple de vecinos y otras con un tercio.
"""
from __future__ import annotations

from . import datos

MUESTRAS = 6            # puntos por lado de cada celda
#: Secciones de pedanías, fuera de la ciudad: Talavera la Nueva y Gamonal.
PEDANIAS = {"01006", "04007"}
#: Secciones que se extienden kilómetros fuera de la ciudad: parte de sus vecinos vive en el campo.
PERIFERIA = {"01004", "02010", "03008", "04003"}


def dentro(x: float, y: float, anillos: list) -> bool:
    c = False
    for r in anillos:
        x1, y1 = r[-1]
        for x2, y2 in r:
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
            x1, y1 = x2, y2
    return c


def secciones() -> list[dict]:
    out = []
    for s in datos.SECCIONES["secciones"]:
        if s["seccion"] in PEDANIAS:
            continue
        xs = [p[0] for r in s["anillos"] for p in r]
        ys = [p[1] for r in s["anillos"] for p in r]
        out.append({**s, "caja": (min(xs), min(ys), max(xs), max(ys))})
    return out


def distrito(x: float, y: float) -> str | None:
    """Distrito censal (01 a 04) de un punto; None si cae fuera del municipio."""
    return next((s["seccion"][:2] for s in datos.SECCIONES["secciones"] if dentro(x, y, s["anillos"])), None)


def poblacion_urbana(secs: list[dict], total: float) -> dict[str, float]:
    """Vecinos de cada sección dentro de la ciudad, para que la suma dé el total de la ciudad."""
    ajuste = datos.POB_MUNICIPIO / sum(s["poblacion"] for s in datos.SECCIONES["secciones"])
    pob = {s["seccion"]: s["poblacion"] * ajuste for s in secs}
    lejos = sum(v for k, v in pob.items() if k in PERIFERIA)
    parte = max(0.0, (total - (sum(pob.values()) - lejos)) / lejos)
    return {k: v * (parte if k in PERIFERIA else 1.0) for k, v in pob.items()}


def reparte(zonas: list, lado: float, total: float) -> dict[str, dict]:
    """Pone a cada zona sus residentes, su renta y su edad. Devuelve el control por sección.

    ``zona.edificios`` es el peso de las viviendas dibujadas; si una sección no tiene ninguna,
    sus vecinos se reparten por igual entre sus celdas.
    """
    secs = secciones()
    objetivo = poblacion_urbana(secs, total)
    trozos: dict[str, list] = {s["seccion"]: [] for s in secs}
    for z in zonas:
        cuenta: dict[str, int] = {}
        for i in range(MUESTRAS):
            for j in range(MUESTRAS):
                x = z.x + lado * ((i + 0.5) / MUESTRAS - 0.5)
                y = z.y + lado * ((j + 0.5) / MUESTRAS - 0.5)
                for s in secs:
                    a, b, c, d = s["caja"]
                    if a <= x <= c and b <= y <= d and dentro(x, y, s["anillos"]):
                        cuenta[s["seccion"]] = cuenta.get(s["seccion"], 0) + 1
                        break
        for cod, n in cuenta.items():
            trozos[cod].append((z, n / MUESTRAS ** 2))
    antes = sum(z.edificios for z in zonas) or 1.0
    suma = {id(z): [0.0, 0.0, 0.0, 0.0] for z in zonas}
    control = {}
    for s in secs:
        partes = trozos[s["seccion"]]
        pesos = [z.edificios * f for z, f in partes]
        previo = sum(pesos) / antes * total
        if sum(pesos) <= 0:
            pesos = [f for _, f in partes]
        peso = sum(pesos)
        if not peso:
            continue
        for (z, _), w in zip(partes, pesos):
            v = objetivo[s["seccion"]] * w / peso
            a = suma[id(z)]
            a[0] += v
            a[1] += v * s["renta"]
            a[2] += v * s["menores_pct"]
            a[3] += v * s["mayores_pct"]
        control[s["seccion"]] = {"ine": round(objetivo[s["seccion"]]), "edificios": round(previo),
                                 "renta": s["renta"], "mayores_pct": s["mayores_pct"],
                                 "menores_pct": s["menores_pct"]}
    faltan = total / (sum(a[0] for a in suma.values()) or 1.0)
    for z in zonas:
        p, r, me, ma = suma[id(z)]
        z.residents = p * faltan
        if p > 0:
            z.renta, z.menores, z.mayores = r / p, me / p, ma / p
    return control
