"""Descarga de OpenStreetMap los datos que necesita el simulador.

Uso:  python3 scripts/descargar_datos.py
Deja los extractos en raw/. Tarda unos segundos por consulta (Overpass).
"""
from __future__ import annotations

import os
import urllib.parse
import urllib.request

AREA = 'area["name"="Talavera de la Reina"]["boundary"="administrative"]["admin_level"="8"]->.a;'
ENDPOINT = "https://overpass-api.de/api/interpreter"
UA = "talavera-sim/1.0 (simulador de negocios; datos abiertos)"

CONSULTAS = {
    "osm_urban.json": f"""[out:json][timeout:180];
{AREA}
(
  way(area.a)["highway"];
  way(area.a)["building"];
  node(area.a)["shop"];
  way(area.a)["shop"];
  node(area.a)["amenity"];
  way(area.a)["amenity"];
  node(area.a)["office"];
  node(area.a)["tourism"];
  node(area.a)["leisure"];
  way(area.a)["leisure"];
  node(area.a)["craft"];
  node(area.a)["healthcare"];
  node(area.a)["public_transport"="platform"];
  node(area.a)["highway"="bus_stop"];
  way(area.a)["landuse"];
);
out geom;""",
    "osm_places.json": f"""[out:json][timeout:60];
{AREA}
(
  node(area.a)["place"~"suburb|neighbourhood|quarter|village|hamlet|locality"];
  way(area.a)["place"~"suburb|neighbourhood|quarter"];
  node(area.a)["tourism"~"attraction|museum|artwork|viewpoint"]["name"];
  way(area.a)["historic"]["name"];
  node(area.a)["historic"]["name"];
);
out center tags;""",
    "osm_water.json": f"""[out:json][timeout:90];
{AREA}
(
  way(area.a)["waterway"~"river|stream|canal"];
  way(area.a)["natural"="water"];
  way(area.a)["landuse"="reservoir"];
  way(area.a)["leisure"="park"];
  way(area.a)["leisure"="garden"];
);
out geom;""",
}


def main() -> None:
    os.makedirs("raw", exist_ok=True)
    for nombre, consulta in CONSULTAS.items():
        destino = os.path.join("raw", nombre)
        if os.path.exists(destino):
            print(f"· {nombre} ya está, no se vuelve a descargar")
            continue
        datos = urllib.parse.urlencode({"data": consulta}).encode()
        peticion = urllib.request.Request(ENDPOINT, data=datos, headers={"User-Agent": UA})
        with urllib.request.urlopen(peticion, timeout=180) as respuesta:
            contenido = respuesta.read()
        with open(destino, "wb") as fh:
            fh.write(contenido)
        print(f"· {nombre}: {len(contenido)/1e6:.1f} MB")


if __name__ == "__main__":
    main()
