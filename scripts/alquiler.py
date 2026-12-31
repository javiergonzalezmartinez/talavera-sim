"""Lee los locales en alquiler publicados y los cruza con el modelo de la ciudad.

Entrada: los textos de las páginas de idealista guardados en raw/alquiler/pagina*.txt
(se obtienen con la herramienta de lectura de páginas del agente; idealista no
sirve las fichas a un cliente HTTP normal).

Salida: docs/alquiler.js con cada local geolocalizado, su calle y el paso peatonal
que el modelo estima en esa calle.
"""
from __future__ import annotations

import glob
import json
import math
import re
import statistics
import unicodedata

FUENTE = "idealista"


def norm(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


PARTICULAS = ("alquiler en ", "local en ", "se alquila ", "alquilo ", "local comercial en ")


def limpia_calle(texto: str) -> str:
    """Deja la calle del anuncio en una calle, o nada si lo que hay es prosa.

    Los textos de los portales mezclan la dirección con la descripción: «alquiler en zona
    céntrica con excelentes oportunidades…» llega como si fuera una calle. Se descarta.
    """
    t = texto.strip()
    bajo = t.lower()
    for pre in PARTICULAS:
        if bajo.startswith(pre):
            t = t[len(pre):].strip()
            bajo = t.lower()
    t = re.sub(r"^C/\s*", "Calle ", t).strip()
    if not t or len(t) > 45 or len(t.split()) > 6 or "." in t:
        return ""
    if t[0].islower():
        return ""
    return t


def parsear() -> list[dict]:
    items: dict[tuple, dict] = {}
    for ruta in sorted(glob.glob("raw/alquiler/pagina*.txt")):
        with open(ruta, encoding="utf-8") as fh:
            texto = fh.read()
        for bloque in re.split(r"Local en ", texto)[1:]:
            cabecera = bloque.split("Talavera de la Reina")[0].strip()
            precio = re.search(r"([\d\.]+)\s*€/mes", bloque)
            metros = re.search(r"(\d+)\s*m²", bloque)
            if not (precio and metros):
                continue
            eurm2 = re.search(r"([\d,]+)\s*€/m²", bloque)
            partes = [p.strip() for p in cabecera.split(",")]
            calle = limpia_calle(partes[0])
            if not calle:
                continue
            numero = None
            coincidencia = re.match(r"^(.*?),\s*(\d+)$", calle)
            if coincidencia:
                calle, numero = coincidencia.group(1), coincidencia.group(2)
            precio_v = int(precio.group(1).replace(".", ""))
            m2 = int(metros.group(1))
            # a veces el número viene como campo propio: "Calle Trinidad, 4, Centro..."
            resto = partes[1:]
            if resto and resto[0].isdigit():
                numero = resto[0]
                resto = resto[1:]
            barrio = resto[0] if resto else ""
            if len(barrio) > 34 or barrio.isdigit():
                barrio = ""
            clave = (norm(calle), numero, precio_v, m2)
            items[clave] = {
                "calle": calle, "numero": numero,
                "barrio": barrio,
                "precio": precio_v, "m2": m2,
                # el €/m² que manda es precio/m²: el de la ficha del portal a veces
                # no cuadra con las dos cifras del propio anuncio (se guarda aparte)
                "eur_m2": round(precio_v / m2, 2),
                **({"eur_m2_anuncio": float(eurm2.group(1).replace(",", "."))}
                   if eurm2 and abs(float(eurm2.group(1).replace(",", "."))
                                    - round(precio_v / m2, 2)) > 0.02 else {}),
                "pie_de_calle": "A pie de calle" in bloque,
                "fuente": FUENTE,
            }
    return list(items.values())


def sin_particulas(nombre: str) -> str:
    """«Avenida de Pío XII» y «Avenida Pío XII» son la misma calle."""
    palabras = [p for p in nombre.split() if p.lower() not in ("de", "del", "la", "el", "los", "las", "al")]
    return " ".join(palabras)


def geolocalizar(items: list[dict]) -> list[dict]:
    """Coloca cada local en la calle del callejero que mejor encaja con su dirección."""
    with open("docs/data.js", encoding="utf-8") as fh:
        crudo = fh.read()
    datos = json.loads(crudo.split("window.DATA=", 1)[1].rstrip(";\n"))
    nombres = datos["names"]
    # coordenadas medias de cada calle y su paso peatonal
    calles: dict[str, dict] = {}
    for s in datos["seg"]:
        idx = s[4]
        if idx < 0:
            continue
        nombre = nombres[idx]
        c = calles.setdefault(nombre, {"x": 0.0, "y": 0.0, "n": 0, "flujo": 0.0})
        c["x"] += (s[0] + s[2]) / 2
        c["y"] += (s[1] + s[3]) / 2
        c["n"] += 1
        c["flujo"] = max(c["flujo"], s[6])
    for c in calles.values():
        c["x"] /= c["n"]
        c["y"] /= c["n"]
    indice = {norm(n): n for n in calles}
    indice.update({norm(sin_particulas(n)): n for n in calles})
    for it in items:
        n = norm(it["calle"])
        if n not in indice:
            n = norm(sin_particulas(it["calle"]))
        objetivo = indice.get(n)
        if objetivo is None:
            # "Calle Trinidad" y "Trinidad", o con el tipo delante
            for clave, original in indice.items():
                if n and (n in clave or clave in n) and abs(len(n) - len(clave)) <= 12:
                    objetivo = original
                    break
        if objetivo:
            c = calles[objetivo]
            it.update({"calle_modelo": objetivo, "x": round(c["x"], 1),
                       "y": round(c["y"], 1), "flujo": int(c["flujo"]), "dentro": True})
        else:
            it.update({"calle_modelo": None, "x": None, "y": None, "flujo": None, "dentro": False})
    return items


def resumen(items: list[dict]) -> dict:
    dentro = [i for i in items if i["dentro"]]
    precios = [i["eur_m2"] for i in dentro if i["eur_m2"]]
    return {
        "total": len(items),
        "colocados": len(dentro),
        "eur_m2_mediana": round(statistics.median(precios), 2) if precios else None,
        "eur_m2_min": min(precios) if precios else None,
        "eur_m2_max": max(precios) if precios else None,
        "barrios": sorted({i["barrio"] for i in items if i["barrio"]}),
    }


def ajusta(items: list[dict]) -> dict:
    """€/m² = base · (m²/120)^metros · (peatones/2.000)^paso, por mínimos cuadrados en logaritmos."""
    with open("docs/data.json", encoding="utf-8") as fh:
        data = json.load(fh)
    paso = {s["name"]: s["footfall"] for s in data["streets"]}
    filas = [((1.0, math.log(i["m2"] / 120), math.log(max(100, paso[i["calle_modelo"]]) / 2000)), math.log(i["eur_m2"]))
             for i in items if i["dentro"] and i["calle_modelo"] in paso]
    # ecuaciones normales, resueltas por Gauss
    a = [[sum(x[i] * x[j] for x, _ in filas) for j in range(3)] + [sum(x[i] * y for x, y in filas)] for i in range(3)]
    for i in range(3):
        a[i] = [v / a[i][i] for v in a[i]]
        for j in range(3):
            if j != i:
                a[j] = [v - a[j][i] * w for v, w in zip(a[j], a[i])]
    c = [f[3] for f in a]
    media = statistics.mean(y for _, y in filas)
    r2 = 1 - (sum((y - sum(p * q for p, q in zip(c, x))) ** 2 for x, y in filas) / sum((y - media) ** 2 for _, y in filas))
    ajuste = {"base": round(math.exp(c[0]), 2), "metros": round(c[1], 3), "paso": round(c[2], 3), "r2": round(r2, 2),
              "anuncios": len(filas)}
    with open("datos/alquiler.json", "w", encoding="utf-8") as fh:
        json.dump(ajuste, fh)
    # la app lee estos números del dataset, que se escribió antes de conocer el paso nuevo de cada calle
    data["costes"]["alquiler"].update({k: ajuste[k] for k in ("base", "metros", "paso")})
    guarda(data)
    return ajuste


def guarda(data: dict) -> None:
    texto = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    with open("docs/data.json", "w", encoding="utf-8") as fh:
        fh.write(texto)
    with open("docs/data.js", "w", encoding="utf-8") as fh:
        fh.write(f"window.DATA={texto};\n")


def main() -> None:
    items = geolocalizar(parsear())
    print("alquiler", ajusta(items))
    datos = {"locales": items, "resumen": resumen(items), "fuente": FUENTE,
             "fecha": "2026-12-30"}
    with open("docs/alquiler.js", "w", encoding="utf-8") as fh:
        fh.write("window.ALQUILER=")
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    r = datos["resumen"]
    print(f"{r['total']} locales, {r['colocados']} colocados en el callejero, "
          f"mediana {r['eur_m2_mediana']} €/m²")


if __name__ == "__main__":
    main()
