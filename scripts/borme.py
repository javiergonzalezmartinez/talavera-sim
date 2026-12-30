"""Empresas nuevas en Talavera, según el Boletín Oficial del Registro Mercantil.

Uso:  python3 scripts/borme.py [hasta AAAA-MM-DD]

Lee los últimos doce meses de la sección de Toledo. Solo salen sociedades: los autónomos no pasan por el
registro. Los cierres no se cuentan, porque al disolverse una empresa el boletín no dice dónde estaba. No se
guarda ningún nombre: solo el mes, la actividad y la calle. Escribe ``datos/borme.json``.
"""
from __future__ import annotations

import collections
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SUMARIO = "https://www.boe.es/datosabiertos/api/borme/sumario/"
TEXTO = "https://www.boe.es/diario_borme/xml.php?id="
CACHE = "raw/borme"
#: División de la CNAE → actividad, tal como se enseña.
CNAE = [((47,), "Comercio"), ((45, 46), "Comercio al por mayor y vehículos"), ((55, 56), "Hostelería"),
        ((41, 42, 43), "Construcción"), ((68,), "Inmobiliarias"), ((86, 87, 88, 75), "Sanidad"),
        ((96, 95), "Servicios personales"), ((85,), "Educación"), ((90, 91, 92, 93), "Ocio y deporte"),
        ((49, 50, 51, 52, 53), "Transporte"), (tuple(range(1, 40)), "Industria y campo"),
        (tuple(range(58, 67)) + tuple(range(69, 75)) + tuple(range(77, 83)), "Servicios a empresas")]
POR_TEXTO = [(r"restaurant|bar(es)?\b|cafeter|hosteler|comidas", "Hostelería"), (r"construc|reforma|obras|alba[ñn]il", "Construcción"),
             (r"inmobili|bienes inmuebles", "Inmobiliarias"), (r"peluquer|est[eé]tica", "Servicios personales"),
             (r"dental|cl[ií]nic|fisioter|sanitari|veterin", "Sanidad"), (r"transporte", "Transporte"),
             (r"al por mayor", "Comercio al por mayor y vehículos"), (r"al por menor|venta", "Comercio"),
             (r"ense[ñn]anza|formaci[oó]n|academia", "Educación"), (r"fabricaci[oó]n|agr[ií]col|ganader", "Industria y campo")]


def pide(url: str, tipo: str = "*/*") -> bytes | None:
    for intento in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(
                url, headers={"Accept": tipo, "User-Agent": "talavera-sim"}), timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:       # ese día no hubo boletín
                return None
        except OSError:
            pass
        time.sleep(2 * (intento + 1))
    raise SystemExit(f"No responde: {url}")


def baja_dia(dia: str) -> None:
    fichero = f"{CACHE}/{dia}.xml"
    if os.path.exists(fichero):
        return
    bruto = pide(SUMARIO + dia, "application/json")
    texto = b""
    if bruto:
        for ident in re.findall(r'"identificador":\s*"(BORME-A-[^"]+)",\s*"titulo":\s*"TOLEDO"', bruto.decode()):
            texto += pide(TEXTO + ident) or b""
    with open(fichero, "wb") as fh:
        fh.write(texto)


def actos(dia: str):
    with open(f"{CACHE}/{dia}.xml", encoding="utf-8") as fh:
        yield from re.findall(r'<p class="parrafo">(.*?)</p>', fh.read(), re.S)


def actividad(acto: str) -> str:
    objeto = m[1] if (m := re.search(r"Objeto social: (.*?)(Domicilio:|$)", acto, re.S)) else ""
    if m := re.search(r"CNAE\D{0,4}(\d\d)", objeto):
        for divisiones, nombre in CNAE:
            if int(m[1]) in divisiones:
                return nombre
    for patron, nombre in POR_TEXTO:
        if re.search(patron, objeto.lower()):
            return nombre
    return "Otras"


def calle(acto: str, calles: dict[str, str]) -> str | None:
    from scripts.locales_overture import via
    m = re.search(r"Domicilio: (.*?)[,(]", acto)
    return calles.get(via(re.sub(r"^(C/|AVDA|CTRA|PLAZA|PASEO)\s*", "", m[1]))) if m else None


def main(hasta: str | None = None) -> None:
    from scripts.locales_overture import via
    fin = datetime.date.fromisoformat(hasta) if hasta else datetime.date.today()
    dias = [(fin - datetime.timedelta(k)) for k in range(365)]
    dias = sorted(d.strftime("%Y%m%d") for d in dias if d.weekday() < 5)
    os.makedirs(CACHE, exist_ok=True)
    with ThreadPoolExecutor(3) as grupo:
        list(grupo.map(baja_dia, dias))
    with open("docs/data.json", encoding="utf-8") as fh:
        calles = {via(n): n for n in json.load(fh)["names"]}
    nacen = [{"mes": f"{dia[:4]}-{dia[4:6]}", "actividad": actividad(acto), "calle": calle(acto, calles)}
             for dia in dias for acto in actos(dia) if "Constitución." in acto and "(TALAVERA DE LA REINA)" in acto]
    meses = sorted({f"{d[:4]}-{d[4:6]}" for d in dias})
    salida = {
        "desde": f"{dias[0][:4]}-{dias[0][4:6]}-{dias[0][6:]}", "hasta": f"{dias[-1][:4]}-{dias[-1][4:6]}-{dias[-1][6:]}",
        "nacen": len(nacen),
        "meses": [{"mes": m, "nacen": sum(n["mes"] == m for n in nacen)} for m in meses],
        "actividades": [{"actividad": a, "nacen": n} for a, n in
                        collections.Counter(n["actividad"] for n in nacen).most_common()],
        "calles": [{"calle": c, "nacen": n} for c, n in
                   collections.Counter(n["calle"] for n in nacen if n["calle"]).most_common(12)],
        "tiendas": [n for n in nacen if n["actividad"] in ("Comercio", "Hostelería", "Servicios personales", "Sanidad")][::-1]}
    with open("datos/borme.json", "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)
    print({k: v for k, v in salida.items() if k != "tiendas"})


if __name__ == "__main__":
    main(*sys.argv[1:])
