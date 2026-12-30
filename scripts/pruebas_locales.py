"""Ejecuta pytest bloqueando conexiones de Python fuera del host local."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def solo_local(evento, args):
    if evento == "socket.connect":
        direccion = args[1]
        host = direccion[0] if isinstance(direccion, tuple) else None
    elif evento == "socket.getaddrinfo":
        host = args[0]
    else:
        return
    if host not in (None, "127.0.0.1", "::1", "localhost"):
        raise RuntimeError("Las pruebas tienen bloqueada la red externa.")


if __name__ == "__main__":
    sys.addaudithook(solo_local)
    sys.exit(pytest.main(sys.argv[1:]))
