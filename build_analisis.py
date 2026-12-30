"""Calcula los análisis y los escenarios del simulador y los deja en docs/analysis.js."""
from __future__ import annotations

import json
import os
import sys
import time

from talavera_sim import analytics as an
from talavera_sim.model import City

ESCENARIOS = {
    "peatonal": lambda: an.pedestrianizar(["Calle Sol", "Calle Trinidad"]),
    "centro": lambda: an.nuevo_centro_comercial(-1500.0, -1500.0),
    "barrio": lambda: an.nuevo_barrio(200.0, 2300.0, 5000),
    "lluvia": an.dia_de_lluvia,
    "domingo": an.domingo_comercial,
    "turismo": an.sin_turismo,
    "noblejas": an.consum_noblejas,
    "mercado": an.mercado_ambulante,
    "bus": lambda: an.linea_bus(-2100.0, 900.0),
    "comarca": an.mas_comarca,
}


def main(part: str = "todo") -> None:
    os.makedirs("docs", exist_ok=True)
    if part in ("todo", "base"):
        t0 = time.time()
        city = City("raw/osm_urban.json")
        city.run()
        snap = an.base_snapshot(city)
        import pickle
        with open("docs/base_snapshot.pkl", "wb") as fh:
            pickle.dump(snap, fh)
        data = an.build_all(city)
        data["meta"] = {"generado": "2026-12-30", "poblacion": round(sum(z.residents for z in city.zones.values()))}
        with open("docs/analysis_base.json", "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        print(f"base lista en {time.time()-t0:.0f}s")

    if part.startswith("esc"):
        import pickle
        with open("docs/base_snapshot.pkl", "rb") as fh:
            an._BASE_CACHE = pickle.load(fh)
        keys = part.split(":")[1].split(",") if ":" in part else list(ESCENARIOS)
        out = {}
        for k in keys:
            t = time.time()
            out[k] = ESCENARIOS[k]()
            print(f"  escenario {k} en {time.time()-t:.0f}s")
        with open(f"docs/esc_{'_'.join(keys)}.json", "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False)

    if part == "merge":
        base = json.load(open("docs/analysis_base.json", encoding="utf-8"))
        esc = {}
        for fn in os.listdir("docs"):
            if fn.startswith("esc_") and fn.endswith(".json"):
                esc.update(json.load(open(os.path.join("docs", fn), encoding="utf-8")))
        base["escenarios"] = esc
        with open("docs/analysis_base.json", "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False)
        with open("docs/analysis.js", "w", encoding="utf-8") as fh:
            fh.write("window.ANALISIS=")
            json.dump(base, fh, ensure_ascii=False, separators=(",", ":"))
            fh.write(";\n")
        print("analysis.js", round(os.path.getsize("docs/analysis.js")/1024), "KB",
              "escenarios", list(esc))


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
