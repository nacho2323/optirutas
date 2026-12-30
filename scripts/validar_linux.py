"""Exercise the production image with local PostgreSQL and simulated providers."""

import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def servidor():
    from unittest.mock import patch

    import requests
    import uvicorn

    def mock_get(url, **kwargs):
        respuesta = requests.Response()
        respuesta.status_code = 200
        if url.startswith("https://osrm.example.org/table/"):
            n = len(url.split("/driving/")[1].split("?")[0].split(";"))
            matriz = [[abs(i - j) * 100 for j in range(n)] for i in range(n)]
            datos = {"code": "Ok", "distances": matriz, "durations": matriz}
        elif url.startswith("https://api.geoapify.com/v1/geocode/"):
            datos = {"results": [{"formatted": "Direccion ficticia", "lat": -32.89, "lon": -68.82}]}
        else:
            raise AssertionError("Unexpected provider route")
        respuesta._content = json.dumps(datos).encode()
        return respuesta

    with patch.object(requests, "get", mock_get):
        uvicorn.run("main:app", host="0.0.0.0", port=8000, access_log=False)


def cliente():
    cookie = ""

    def llamar(ruta, status, datos=None):
        nonlocal cookie
        cabeceras = {"Content-Type": "application/json", "Origin": "https://portfolio.example.org"}
        if cookie:
            cabeceras["Cookie"] = cookie
        solicitud = Request(
            f"http://127.0.0.1:8000/api/v1/{ruta}",
            data=json.dumps(datos).encode() if datos is not None else None,
            headers=cabeceras,
        )
        try:
            respuesta = urlopen(solicitud, timeout=30)
        except HTTPError as error:
            respuesta = error
        with respuesta:
            assert respuesta.status == status, (ruta, respuesta.status, status)
            nueva = respuesta.headers.get("Set-Cookie")
            if nueva:
                cookie = nueva.split(";", 1)[0]
                if ruta != "auth/logout":
                    assert all(
                        flag in nueva.lower() for flag in ("httponly", "secure", "samesite=lax")
                    )
            return json.load(respuesta)

    datos = {
        "email": "qa-linux@example.com",
        "contrasena": "LinuxFixture123!",
        "confirmar_contrasena": "LinuxFixture123!",
        "nombre_completo": "Usuario ficticio",
        "telefono": "+54 9 261 555-0100",
        "tipo_vehiculo": "moto",
        "patente": "QA123AA",
        "capacidad_carga_kg": 50,
    }
    llamar("salud", 200)
    llamar("auth/me", 401)
    llamar("auth/registro/chofer-independiente", 201, datos)
    llamar("auth/logout", 200, {})
    llamar("auth/me", 401)
    llamar("auth/login", 200, {k: datos[k] for k in ("email", "contrasena")})
    assert llamar("auth/me", 200)["email"] == datos["email"]
    assert llamar("geocoding/buscar?q=Prueba", 200)[0]["direccion"] == "Direccion ficticia"
    llamar("depositos", 201, {"nombre": "Base ficticia", "latitud": -32.9, "longitud": -68.8})
    parada = llamar(
        "clientes",
        201,
        {
            "nombre": "Cliente ficticio",
            "direccion": "Prueba",
            "latitud": -32.89,
            "longitud": -68.82,
        },
    )
    resultado = llamar(
        "rutas/optimizar", 200, {"paradas": [{"cliente_id": parada["id"], "carga_kg": 5}]}
    )
    assert len(resultado["paradas"]) == 1
    llamar("auth/logout", 200, {})
    llamar("auth/me", 401)
    print("API, PostgreSQL, cookies, Geoapify simulado y optimizacion con OSRM simulado: OK")


if __name__ == "__main__":
    {"servidor": servidor, "cliente": cliente}[sys.argv[1]]()
