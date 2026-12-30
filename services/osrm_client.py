from functools import lru_cache
from math import isfinite
from time import monotonic

import requests

from core.config import settings
from services.limites import Intervalo

_turno = Intervalo(1.05)


def _formatear_coordenadas(coordenadas: list) -> str:
    # OSRM pide las coordenadas en formato "longitud,latitud" (ojo, al revés que Google Maps)
    return ";".join(f"{coord['longitud']},{coord['latitud']}" for coord in coordenadas)


@lru_cache(maxsize=16)
def _demo_cache(url: str, ventana: int) -> dict:
    for intento in range(2):
        with _turno:
            respuesta = requests.get(
                url,
                timeout=10,
                allow_redirects=False,
                headers={"User-Agent": f"OptiRutas-Demo/1.0 (+{settings.frontend_url})"},
            )
            if respuesta.status_code in (502, 503, 504) and intento == 0:
                continue
            if respuesta.status_code != 200:
                raise ValueError("OSRM no pudo atender la solicitud en este momento")
            return _validar_respuesta(respuesta.json())
    raise RuntimeError("OSRM no disponible")


def _validar_respuesta(datos: dict) -> dict:
    if not isinstance(datos, dict) or datos.get("code") != "Ok":
        mensaje = (
            datos.get("message", "Respuesta inválida")
            if isinstance(datos, dict)
            else "Respuesta inválida"
        )
        raise ValueError(f"Error de OSRM: {mensaje}")
    return datos


def _pedir_osrm(url: str) -> dict:
    """GET compartido por los endpoints de OSRM que usa este cliente (table/
    route): misma conexión, mismo chequeo de `code` y mismo envoltorio de
    error â€” cada función pública solo arma su URL y lee su forma de respuesta."""
    try:
        if settings.osrm_base_url.rstrip("/") == "https://router.project-osrm.org":
            return _demo_cache(url, int(monotonic() // 180))
        else:
            respuesta = requests.get(url, timeout=10)
        respuesta.raise_for_status()  # Lanza error si la API de OSRM falla
        datos = respuesta.json()
    except requests.exceptions.RequestException as e:
        raise Exception("Falla de conexión con la capa de tránsito (OSRM)") from e

    return _validar_respuesta(datos)


def obtener_matriz_osrm(coordenadas: list) -> dict:
    """
    Se conecta a la API de OSRM para obtener la matriz asimétrica
    de distancias y tiempos de tránsito reales.
    """
    string_coordenadas = _formatear_coordenadas(coordenadas)
    # Pedimos específicamente que nos devuelva 'distance' (metros) y 'duration' (segundos)
    url = f"{settings.osrm_base_url}/table/v1/driving/{string_coordenadas}?annotations=distance,duration"
    datos = _pedir_osrm(url)
    n = len(coordenadas)
    for clave in ("distances", "durations"):
        matriz = datos.get(clave)
        if (
            not isinstance(matriz, list)
            or len(matriz) != n
            or any(not isinstance(fila, list) or len(fila) != n for fila in matriz)
        ):
            raise ValueError("OSRM devolvió una matriz incompleta")
        if any(valor is None for fila in matriz for valor in fila):
            raise ValueError("OSRM no encontró un camino entre algunas ubicaciones")
        if any(
            type(valor) not in (int, float) or not isfinite(valor) or valor < 0
            for fila in matriz
            for valor in fila
        ):
            raise ValueError("OSRM devolvió distancias o duraciones inválidas")
    return {
        "matriz_distancias_metros": datos["distances"],
        "matriz_tiempos_segundos": datos["durations"],
    }


def obtener_geometria_osrm(coordenadas: list) -> list[list[tuple[float, float]]]:
    """Traza real (siguiendo calles) que pasa por `coordenadas` en orden, separada
    por tramo â€” un tramo por cada par de coordenadas consecutivas (depósitoâ†’parada,
    paradaâ†’parada) â€” para que el mapa pueda ocultar los tramos ya recorridos a
    medida que se completan paradas, sin pedirle a OSRM una traza por tramo (este
    cliente sigue apuntando al servidor demo público de OSRM, con rate-limiting).
    `steps=true` hace que OSRM ya divida la respuesta en `legs`, uno por tramo, así
    que alcanza con un solo request. Devuelve puntos en (latitud, longitud), al
    revés del GeoJSON que da OSRM, para que Leaflet los use sin transformar."""
    string_coordenadas = _formatear_coordenadas(coordenadas)
    url = (
        f"{settings.osrm_base_url}/route/v1/driving/{string_coordenadas}"
        "?overview=full&geometries=geojson&steps=true"
    )
    datos = _pedir_osrm(url)
    return [
        [(lat, lon) for paso in tramo["steps"] for lon, lat in paso["geometry"]["coordinates"]]
        for tramo in datos["routes"][0]["legs"]
    ]
