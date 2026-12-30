"""Perfil local de OR-Tools con matrices sinteticas y procesos independientes."""

import json
import os
import random
import secrets
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter, process_time

os.environ.setdefault("JWT_SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("DATABASE_URL", "postgresql://localhost/benchmark")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def ejecutar(n):
    from main import app
    from routing.solver import resolver_ruteo

    assert app
    inicio = perf_counter()
    rng = random.Random(42)
    puntos = [(rng.randrange(200), rng.randrange(200)) for _ in range(n + 1)]
    distancias = [[abs(x - a) + abs(y - b) for a, b in puntos] for x, y in puntos]
    solver = perf_counter()
    cpu_inicio = process_time()
    resultado = resolver_ruteo(distancias, [0] + [1] * n, [n])
    cpu_solver = process_time() - cpu_inicio
    fin = perf_counter()
    clientes = [
        p["nodo_id"]
        for r in resultado["rutas"]
        for p in r["ruta_secuencial_nodos"]
        if p["nodo_id"] != 0
    ]
    assert sorted(clientes) == list(range(1, n + 1))
    assert all(r["carga_total"] <= n for r in resultado["rutas"])
    if os.name == "nt":
        pico = (
            int(
                subprocess.check_output(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-Command",
                        f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64",
                    ]
                )
            )
            / 2**20
        )
    else:
        import resource

        pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(
        json.dumps(
            {
                "clientes": n,
                "atendidos": len(clientes),
                "distancia": resultado["distancia_total_flota"],
                "estado": resultado["estado"],
                "solver": fin - solver,
                "cpu_solver": cpu_solver,
                "total": fin - inicio,
                "memoria": pico,
            }
        )
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ejecutar(int(sys.argv[1]))
    else:
        for n in (10, 50, 100, 200):
            filas = [
                json.loads(subprocess.check_output([sys.executable, __file__, str(n)]))
                for _ in range(3)
            ]
            print(
                json.dumps(
                    {
                        "clientes": n,
                        "corridas": filas,
                        "mediana": {
                            k: statistics.median(f[k] for f in filas)
                            for k in ("memoria", "total", "solver", "cpu_solver")
                        },
                        "maximo": {
                            k: max(f[k] for f in filas)
                            for k in ("memoria", "total", "solver", "cpu_solver")
                        },
                    }
                ),
                flush=True,
            )
