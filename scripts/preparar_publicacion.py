"""Exporta la demo autorizada sin copiar Git, datos ni artefactos locales."""

import shutil
import subprocess
from pathlib import Path, PurePosixPath

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "_publicacion"
CARPETAS = {"alembic", "api", "core", "db", "frontend", "routing", "scripts", "services", "tests"}
RAIZ_PERMITIDA = {
    ".dockerignore",
    ".env.example",
    ".gitignore",
    "alembic.ini",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "DEPLOYMENT.md",
    "DESIGN.md",
    "docker-compose.yml",
    "Dockerfile",
    "Dockerfile.api",
    "main.py",
    "PRODUCT.md",
    "pyproject.toml",
    "railway.json",
    "README.md",
    "uv.lock",
}
WORKFLOW = ".github/workflows/optirutas-linux-validation.yml"


def exportar():
    nombres = (
        subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=RAIZ,
        )
        .decode("utf-8")
        .split("\0")
    )
    seleccion = []
    for nombre in sorted(set(nombres) - {""}):
        ruta = PurePosixPath(nombre)
        if not (nombre in RAIZ_PERMITIDA or ruta.parts[0] in CARPETAS or nombre == WORKFLOW):
            continue
        if any(
            parte.startswith(".env")
            and parte != ".env.example"
            or parte in {".git", ".vercel", ".venv", "node_modules", "__pycache__", "dist"}
            for parte in ruta.parts
        ) or ruta.suffix.lower() in {
            ".db",
            ".sqlite",
            ".sqlite3",
            ".dump",
            ".backup",
            ".log",
            ".pem",
            ".key",
        }:
            raise SystemExit(f"Revisar archivo inesperado: {nombre}")
        origen = RAIZ / nombre
        if not origen.is_file() or origen.is_symlink() or not origen.resolve().is_relative_to(RAIZ):
            raise SystemExit(f"Revisar ruta inesperada: {nombre}")
        seleccion.append(nombre)
    if DESTINO.exists():
        raise SystemExit(
            "La carpeta _publicacion ya existe. Conserva la copia y usa un destino nuevo."
        )
    for nombre in seleccion:
        salida = DESTINO / nombre
        salida.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RAIZ / nombre, salida)
    manifiesto = RAIZ / "PUBLICACION.archivos.txt"
    manifiesto.write_text("\n".join(seleccion) + "\n", encoding="utf-8")
    print(f"{len(seleccion)} archivos. Revisar PUBLICACION.archivos.txt.")


if __name__ == "__main__":
    exportar()
