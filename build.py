"""Construye el dataset completo: ejecuta los tres tipos de día y escribe docs/data.json."""
from __future__ import annotations

import json
import os
import sys
import time

from talavera_sim import export
from talavera_sim.dataset import RAW, cargar


def main(raw: str = RAW, out: str = "docs/data.json") -> dict:
    t0 = time.time()
    print("· construyendo la ciudad (red, viviendas, negocios)…")
    city = cargar(raw)
    print(f"  {len(city.segments)} segmentos, {len(city.businesses)} negocios, "
          f"{round(sum(z.residents for z in city.zones.values()))} habitantes")

    print("· día laborable…")
    city.run()
    print(f"  {time.time()-t0:.0f}s")

    print("· sábado…")
    weekend = cargar(raw)
    weekend.run(rates=export.WEEKEND_RATES, visitor_share=export.FUERA["sabado"])
    print(f"  {time.time()-t0:.0f}s")

    print("· domingo…")
    sunday = cargar(raw)
    sunday.run(rates=export.SUNDAY_RATES, visitor_share=export.FUERA["domingo"])
    print(f"  {time.time()-t0:.0f}s")

    city.calibra_ventas(weekend, sunday)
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
    print(f"  pases/día: {data['meta']['pases_dia']:,}")
    return data


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
