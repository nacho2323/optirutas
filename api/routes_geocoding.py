from fastapi import APIRouter, Depends, Query

from api.dependencies import obtener_usuario_actual
from api.schemas_geocoding import DireccionSugerida, ResultadoBusquedaDireccion
from core.config import settings
from db.modelos import Usuario
from services import geoapify_client, nominatim_client

proveedor = geoapify_client if settings.geocoding_provider == "geoapify" else nominatim_client
geocodificar = proveedor.geocodificar
geocodificar_inverso = proveedor.geocodificar_inverso

from services.limites import LimiteVentana

_limite_usuario = LimiteVentana(30, 60)

router = APIRouter(prefix="/api/v1/geocoding", tags=["Geocoding"])


@router.get("/inverso", response_model=DireccionSugerida)
def geocoding_inverso(
    latitud: float = Query(..., ge=-90, le=90),
    longitud: float = Query(..., ge=-180, le=180),
    usuario: Usuario = Depends(obtener_usuario_actual),
):
    if settings.geocoding_provider == "geoapify" and not _limite_usuario.permitir(usuario.id):
        return DireccionSugerida(direccion=None)
    return DireccionSugerida(direccion=geocodificar_inverso(latitud, longitud))


@router.get("/buscar", response_model=list[ResultadoBusquedaDireccion])
def geocoding_buscar(
    q: str = Query(..., min_length=3, max_length=300),
    usuario: Usuario = Depends(obtener_usuario_actual),
):
    if settings.geocoding_provider == "geoapify" and not _limite_usuario.permitir(usuario.id):
        return []
    return geocodificar(q)
