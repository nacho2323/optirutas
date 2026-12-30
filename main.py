from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from api.frontend_estatico import montar_frontend
from api.routes import router as router_ruteo
from api.routes_auth import router as router_auth
from api.routes_clientes import router as router_clientes
from api.routes_depositos import router as router_depositos
from api.routes_empresa import router as router_empresa
from api.routes_entregas_pendientes import router as router_entregas_pendientes
from api.routes_geocoding import router as router_geocoding
from api.routes_google import router as router_google
from api.routes_incidencias import router as router_incidencias
from api.routes_rutas import router as router_rutas
from core.config import settings
from services.limites import LimiteVentana

_limite_login = LimiteVentana(30, 60)
_limite_registro = LimiteVentana(20, 60)
_limite_optimizacion = LimiteVentana(30, 60)

app = FastAPI(
    title="API de Optimización de Rutas - Gran Mendoza",
    description="Motor de optimización VRPTW basado en Google OR-Tools",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def proteger_api(request: Request, call_next) -> Response:
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    origin = request.headers.get("origin")
    if (
        settings.entorno == "produccion"
        and request.method not in {"GET", "HEAD", "OPTIONS"}
        and origin
        and origin != settings.frontend_url
    ):
        return Response(status_code=403)
    if settings.entorno == "produccion" and request.method == "POST":
        ruta = request.url.path.rstrip("/")
        limite = None
        if ruta == "/api/v1/auth/login":
            limite = _limite_login
        elif (
            ruta.startswith("/api/v1/auth/registro/")
            or ruta == "/api/v1/auth/google/completar-registro"
        ):
            limite = _limite_registro
        elif ruta == "/api/v1/optimizar":
            limite = _limite_optimizacion
        if limite and not limite.permitir("global"):
            return Response(
                status_code=429, headers={"Retry-After": "60", "Cache-Control": "no-store"}
            )
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


app.include_router(router_ruteo)
app.include_router(router_auth)
app.include_router(router_google)
app.include_router(router_clientes)
app.include_router(router_depositos)
app.include_router(router_geocoding)
app.include_router(router_rutas)
app.include_router(router_incidencias)
app.include_router(router_entregas_pendientes)
app.include_router(router_empresa)


@app.get("/api/v1/salud", include_in_schema=False)
def salud() -> dict[str, str]:
    return {"estado": "ok"}


# Debe ir al final: es un catch-all que no tiene que tapar los routers de arriba.
montar_frontend(app, Path(__file__).parent / "frontend" / "dist")
