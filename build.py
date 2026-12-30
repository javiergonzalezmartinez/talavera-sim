"""Construye el dataset completo: ejecuta los tres tipos de día y escribe docs/data.json."""
from __future__ import annotations

import json
import os
import sys
import time

from talavera_sim import export
from talavera_sim.model import City


def main(raw: str = "raw/osm_urban.json", out: str = "docs/data.json") -> dict:
    t0 = time.time()
    print("· construyendo la ciudad (red, viviendas, negocios)…")
    city = City(raw)
    print(f"  {len(city.segments)} segmentos, {len(city.businesses)} negocios, "
          f"{round(sum(z.residents for z in city.zones.values()))} habitantes")

    print("· día laborable…")
    city.run()
    print(f"  {time.time()-t0:.0f}s")

    print("· sábado…")
    weekend = City(raw)
    weekend.run(rates=export.WEEKEND_RATES)
    print(f"  {time.time()-t0:.0f}s")

    print("· domingo…")
    sunday = City(raw)
    sunday.run(rates=export.SUNDAY_RATES)
    print(f"  {time.time()-t0:.0f}s")

    print("· exportando…")
    data = export.build(city, weekend, sunday, places_path="raw/osm_places.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    export.save(data, out)
    # la app carga un .js, no un .json: se escribe en el mismo paso para que nunca
    # se queden desincronizados
    js = out.replace(".json", ".js")
    with open(js, "w", encoding="utf-8") as fh:
        fh.write("window.DATA=")
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    size = os.path.getsize(out) / 1e6
    print(f"  {out}  {size:.1f} MB")
    print(f"  viajes peatonales/día: {data['meta']['viajes_peatones_dia']:,}")
    print(f"  pases/día: {data['meta']['pases_dia']:,}")
    return data


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
