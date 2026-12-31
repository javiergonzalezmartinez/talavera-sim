"""Reconstruye todos los datos de la app, en orden y en paralelo.

Uso:  python3 build_todo.py

Con ``raw/osm_urban.json`` descargado parte de OpenStreetMap; sin él, de docs/data.json.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from build_analisis import ESCENARIOS

#: Cada paso necesita los ficheros del anterior; dentro de un paso todo va en paralelo.
PASOS = [
    [["build.py"]],
    [["scripts/alquiler.py"]],
    [["build_analisis.py", "base"], ["build_avanzado.py"]],
    [["build_sensibilidad.py"], ["build_robustez.py"], ["build_locales.py"], ["build_traspasos.py"], ["build_farmacias.py"],
     *(["build_analisis.py", f"esc:{k}"] for k in ESCENARIOS)],
    [["build_analisis.py", "merge"]],
    [["scripts/contraste.py"]],
]


def corre(orden: list[str]) -> None:
    t = time.time()
    entorno = {**os.environ, "PYTHONPATH": "."}
    r = subprocess.run([sys.executable, *orden], env=entorno, capture_output=True, text=True)
    print(f"· {' '.join(orden)} ({time.time() - t:.0f}s)\n{r.stdout}", end="", flush=True)
    if r.returncode:
        raise SystemExit(r.stderr)


def main() -> None:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    with ThreadPoolExecutor(os.cpu_count()) as grupo:
        for paso in PASOS:
            list(grupo.map(corre, paso))


if __name__ == "__main__":
    main()
