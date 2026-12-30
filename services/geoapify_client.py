from functools import lru_cache
from time import monotonic

import requests
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from core.config import settings
from db.sesion import engine
from services.limites import Intervalo

_turno = Intervalo(0.26)


def _reservar() -> bool:
    # Transacción independiente: contar incluso si el proveedor falla o el usuario cancela.
    with engine.begin() as conexion:
        return (
            conexion.scalar(
                text("""
            INSERT INTO consumo_geoapify (dia, solicitudes)
            VALUES ((CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date, 1)
            ON CONFLICT (dia) DO UPDATE SET solicitudes = consumo_geoapify.solicitudes + 1
            WHERE consumo_geoapify.solicitudes < :limite
            RETURNING solicitudes
        """),
                {"limite": settings.geoapify_daily_limit},
            )
            is not None
        )


class GeocodificacionNoDisponible(Exception):
    pass


@lru_cache(maxsize=256)
def _consultar_cache(endpoint: str, ventana: int, **params) -> list[dict]:
    if not settings.geoapify_api_key:
        raise GeocodificacionNoDisponible from None
    try:
        with _turno:
            if not _reservar():
                raise GeocodificacionNoDisponible from None
            respuesta = requests.get(
                f"https://api.geoapify.com/v1/geocode/{endpoint}",
                params={
                    **params,
                    "lang": "es",
                    "format": "json",
                    "apiKey": settings.geoapify_api_key,
                },
                timeout=5,
                allow_redirects=False,
            )
            if respuesta.status_code != 200:
                raise GeocodificacionNoDisponible from None
            datos = respuesta.json()
    except (TimeoutError, SQLAlchemyError, requests.RequestException, ValueError):
        # No registrar URLs ni excepciones del proveedor: pueden contener la clave.
        raise GeocodificacionNoDisponible from None
    filas = datos.get("results") if isinstance(datos, dict) else None
    if not isinstance(filas, list):
        return []
    return [
        r
        for r in filas
        if isinstance(r, dict) and isinstance(r.get("formatted"), str) and r["formatted"].strip()
    ]


def _consultar(endpoint: str, **params) -> list[dict]:
    try:
        return _consultar_cache(endpoint, int(monotonic() // 300), **params)
    except GeocodificacionNoDisponible:
        return []


def geocodificar(direccion: str, limite: int = 5) -> list[dict]:
    filas = _consultar(
        "autocomplete", text=direccion.strip(), filter="countrycode:ar", limit=limite
    )
    resultados = []
    for fila in filas[:limite]:
        try:
            lat, lon = float(fila["lat"]), float(fila["lon"])
        except (KeyError, ValueError, TypeError):
            continue
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            resultados.append({"direccion": fila["formatted"], "latitud": lat, "longitud": lon})
    return resultados


def geocodificar_inverso(latitud: float, longitud: float) -> str | None:
    filas = _consultar("reverse", lat=latitud, lon=longitud, limit=1)
    return filas[0]["formatted"] if filas else None
