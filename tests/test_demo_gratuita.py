from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from threading import Event

import pytest
import requests
from fastapi.testclient import TestClient

from core.config import settings
from main import app
from services import geoapify_client, osrm_client
from tests.test_optimizar_vrp import CLIENTE_A, _pedido
from tests.test_osrm_client import COORDENADAS, RespuestaFalsa


@pytest.mark.parametrize("cantidad", [2, 3, 5])
def test_concurrencia_api(monkeypatch, cantidad):
    inicio, terminar = Event(), Event()

    def matriz(*args):
        inicio.set()
        assert terminar.wait(10)
        raise ValueError("Error simulado")

    monkeypatch.setattr("api.routes.obtener_matriz_osrm", matriz)
    pedido = _pedido([{**CLIENTE_A, "demanda_carga": 1}])
    with TestClient(app) as client, ThreadPoolExecutor(cantidad) as pool:
        primero = pool.submit(client.post, "/api/v1/optimizar", json=pedido)
        try:
            assert inicio.wait(5)
            otros = [
                pool.submit(client.post, "/api/v1/optimizar", json=pedido)
                for _ in range(cantidad - 1)
            ]
            assert all(r.result(5).status_code == 429 for r in otros)
            assert client.get("/api/v1/salud").status_code == 200
        finally:
            terminar.set()
        assert primero.result(5).status_code == 502
        assert client.post("/api/v1/optimizar", json=pedido).status_code == 502


def test_osrm_matriz_nula(monkeypatch):
    monkeypatch.setattr(
        osrm_client.requests,
        "get",
        lambda *a, **k: RespuestaFalsa(
            {"code": "Ok", "distances": [[0, None], [1, 0]], "durations": [[0, 1], [1, 0]]}
        ),
    )
    monkeypatch.setattr(settings, "osrm_base_url", "http://osrm.test")
    with pytest.raises(ValueError, match="camino"):
        osrm_client.obtener_matriz_osrm(COORDENADAS)


def test_geoapify_formato_y_corte_diario(monkeypatch):
    monkeypatch.setattr(settings, "geoapify_api_key", "clave-ficticia")
    monkeypatch.setattr(geoapify_client, "_turno", nullcontext())
    reservas = iter([True, True, False])
    monkeypatch.setattr(geoapify_client, "_reservar", lambda: next(reservas))
    urls = []

    def respuesta(url, **kwargs):
        assert kwargs["allow_redirects"] is False
        urls.append(url)
        res = requests.Response()
        res.status_code = 200
        res._content = b'{"results":[{"formatted":"Punto ficticio","lat":-32.9,"lon":-68.8}]}'
        return res

    monkeypatch.setattr(geoapify_client.requests, "get", respuesta)
    geoapify_client._consultar_cache.cache_clear()
    assert geoapify_client.geocodificar("Punto ficticio")[0]["latitud"] == -32.9
    assert geoapify_client.geocodificar("Punto ficticio")
    assert geoapify_client.geocodificar_inverso(-32.9, -68.8) == "Punto ficticio"
    assert geoapify_client.geocodificar("Otra consulta") == []
    assert len(urls) == 2
    geoapify_client._consultar_cache.cache_clear()


@pytest.mark.parametrize("n", [101, 201])
def test_osrm_publico_puede_rechazar_matriz_grande(monkeypatch, n):
    monkeypatch.setattr(settings, "osrm_base_url", "https://router.project-osrm.org")
    monkeypatch.setattr(osrm_client, "_turno", nullcontext())

    def respuesta(url, **kwargs):
        assert "OptiRutas-Demo" in kwargs["headers"]["User-Agent"]
        assert kwargs["allow_redirects"] is False
        assert url.split("/driving/")[1].split("?")[0].count(";") == n - 1
        res = requests.Response()
        res.status_code = 400
        return res

    monkeypatch.setattr(osrm_client.requests, "get", respuesta)
    with pytest.raises(ValueError, match="OSRM"):
        osrm_client.obtener_matriz_osrm([COORDENADAS[0]] * n)


def test_pausa_entre_solicitudes(monkeypatch):
    from services import limites

    reloj = [0.0]

    def avanzar(segundos):
        reloj[0] += segundos

    monkeypatch.setattr(limites, "monotonic", lambda: reloj[0])
    monkeypatch.setattr(limites, "sleep", avanzar)
    for intervalo in (1.05, 0.26):
        puerta = limites.Intervalo(intervalo)
        with puerta:
            avanzar(0.2)
        salida = reloj[0]
        with puerta:
            assert reloj[0] == pytest.approx(salida + intervalo)


def test_geoapify_sin_clave_funciona_en_modo_manual(monkeypatch):
    monkeypatch.setattr(settings, "geoapify_api_key", "")
    geoapify_client._consultar_cache.cache_clear()
    assert geoapify_client.geocodificar("Punto ficticio") == []
    assert geoapify_client.geocodificar_inverso(-32.9, -68.8) is None


def test_jwt_vencido_y_alterado():
    import uuid
    from datetime import UTC, datetime, timedelta

    from jose import jwt

    from core.seguridad import crear_token_acceso, decodificar_token

    uid = uuid.uuid4()
    valido = crear_token_acceso(uid, "chofer", None)
    assert decodificar_token(valido)["sub"] == str(uid)
    cabecera, cuerpo, firma = valido.split(".")
    letra = "A" if firma[0] != "A" else "B"
    with pytest.raises(ValueError):
        decodificar_token(f"{cabecera}.{cuerpo}.{letra}{firma[1:]}")
    vencido = jwt.encode(
        {"sub": str(uid), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(ValueError):
        decodificar_token(vencido)


@pytest.mark.parametrize("status, intentos", [(429, 1), (503, 2)])
def test_osrm_reintentos_acotados(monkeypatch, status, intentos):
    monkeypatch.setattr(settings, "osrm_base_url", "https://router.project-osrm.org")
    monkeypatch.setattr(osrm_client, "_turno", nullcontext())
    llamadas = []

    def respuesta(url, **kwargs):
        llamadas.append(url)
        res = requests.Response()
        res.status_code = status
        return res

    monkeypatch.setattr(osrm_client.requests, "get", respuesta)
    with pytest.raises(ValueError, match="OSRM"):
        osrm_client.obtener_matriz_osrm(COORDENADAS)
    assert len(llamadas) == intentos


def test_osrm_timeout_sale_con_error(monkeypatch):
    monkeypatch.setattr(settings, "osrm_base_url", "http://osrm.test")

    def timeout(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr(osrm_client.requests, "get", timeout)
    with pytest.raises(Exception, match="OSRM"):
        osrm_client.obtener_matriz_osrm(COORDENADAS)


def test_neon_requiere_tls_y_conexion_directa():
    from pydantic import ValidationError

    from tests.test_produccion import produccion

    agrupada = "postgresql://qa:example@ep-demo-pooler.region.neon.tech/demo?sslmode=require"
    directa = "postgresql://qa:example@ep-demo.region.neon.tech/demo?sslmode=require"
    assert produccion(
        database_url=agrupada, database_url_direct=directa
    ).database_url_direct.endswith("?sslmode=require")
    for incorrecta in ("", agrupada, directa.replace("require", "disable")):
        with pytest.raises(ValidationError):
            produccion(database_url=agrupada, database_url_direct=incorrecta)
