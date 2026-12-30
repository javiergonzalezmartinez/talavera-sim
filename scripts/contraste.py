"""Contrasta los negocios reales de la ciudad con los que el modelo ve viables.

Lee docs/analysis_base.json y docs/avanzado.js, calcula el contraste y lo deja dentro
de docs/analysis_base.json y docs/analysis.js.
"""
from __future__ import annotations

import json

from talavera_sim import analytics as an


def main() -> None:
    base = json.load(open("docs/analysis_base.json", encoding="utf-8"))
    av = open("docs/avanzado.js", encoding="utf-8").read()
    av = json.loads(av[av.index("=") + 1:].rstrip().rstrip(";"))
    viables = {t["id"]: t["gana_dentro"] for t in av["tipos"]}
    contraste = an.analisis_contraste(base["categorias"]["tabla"], viables,
                                      base["meta"]["poblacion"], probadas=140)
    base["contraste"] = contraste
    json.dump(base, open("docs/analysis_base.json", "w", encoding="utf-8"), ensure_ascii=False)
    with open("docs/analysis.js", "w", encoding="utf-8") as fh:
        fh.write("window.ANALISIS=")
        json.dump(base, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(contraste["resumen"])
    for f in contraste["filas"]:
        print(f'{f["reales"]:5d} {str(f["viables_mejor"]):>4s}  {f["categoria"][:34]:34s} {f["veredicto"]}')


if __name__ == "__main__":
    main()
