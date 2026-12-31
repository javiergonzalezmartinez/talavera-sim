"""Las farmacias en venta que publican las gestoras, tal y como las publican.

Una farmacia no se puede poner en una calle: el traspaso es de la licencia, la dirección no se da
hasta contactar y el precio casi nunca está en la ficha. Lo que sí se puede copiar es lo que la
gestora declara (provincia, tipología, banda de facturación, si el local es en propiedad) y su
estado. Eso es lo que sale en la app, con la fecha de la consulta y el enlace.

Entrada: datos/farmacias.json (a mano, con su fuente y su fecha).
Salida: docs/farmacias.js.
"""
from __future__ import annotations

import json

ENTRADA = "datos/farmacias.json"
SALIDA = "docs/farmacias.js"
ESTADOS = {"en venta", "vendida", "reservada"}


def valida(d: dict) -> dict:
    """Que nada entre sin fuente, sin fecha o con un estado que la app no sepa pintar."""
    if not d.get("consultado"):
        raise ValueError("falta la fecha de la consulta")
    for f in d["farmacias"]:
        for campo in ("gestora", "titulo", "provincia", "estado", "url"):
            if not f.get(campo):
                raise ValueError(f"{f.get('ref', '?')}: falta {campo}")
        if f["estado"] not in ESTADOS:
            raise ValueError(f"{f['ref']}: estado desconocido {f['estado']!r}")
        if not f["url"].startswith("https://"):
            raise ValueError(f"{f['ref']}: el enlace no es https")
    return d


def main() -> None:
    with open(ENTRADA, encoding="utf-8") as fh:
        d = valida(json.load(fh))
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write("window.FARMACIAS=")
        json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(json.dumps({"farmacias": len(d["farmacias"]), "consultado": d["consultado"],
                      "en_venta": sum(1 for f in d["farmacias"] if f["estado"] == "en venta")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
