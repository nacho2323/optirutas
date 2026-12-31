from secrets import token_urlsafe
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.capacidad import turno_solver
from api.dependencies import get_db
from core.config import Settings, settings
from core.seguridad import crear_token_acceso
from db.modelos import RolUsuario
from main import app
from tests.conftest import payload_chofer


def produccion(**cambios):
    datos = {
        "entorno": "produccion",
        "frontend_url": "https://demo.example.org",
        "jwt_secret_key": token_urlsafe(48),
        "osrm_base_url": "http://osrm.railway.internal:5000",
        "nominatim_base_url": "https://geo.example.org",
        "database_url": "postgres://localhost/prueba",
    }
    return Settings(_env_file=None, **(datos | cambios))


@pytest.mark.parametrize(
    "cambio",
    [
        {"frontend_url": "*"},
        {"frontend_url": "http://localhost:5174"},
        {"frontend_url": "https://demo.example.org/login"},
        {"jwt_secret_key": "corta"},
        {"nominatim_base_url": "https://nominatim.openstreetmap.org"},
        {"osrm_base_url": "https://router.project-osrm.org"},
    ],
)
def test_produccion_rechaza_configuracion_insegura(cambio):
    with pytest.raises(ValidationError):
        produccion(**cambio)


def test_origen_y_callback():
    config = produccion()
    assert config.google_redirect_uri == "https://demo.example.org/api/v1/auth/google/callback"
    assert config.database_url.startswith("postgresql+psycopg://")


def test_optimizador_legado_anonimo_no_consume_cupo(monkeypatch):
    monkeypatch.setattr(settings, "entorno", "produccion")

    def acceso_inesperado(*args):
        pytest.fail("Una solicitud anónima no debe usar el cupo ni el solver")

    monkeypatch.setattr("services.limites.LimiteVentana.permitir", acceso_inesperado)
    monkeypatch.setitem(app.dependency_overrides, turno_solver, acceso_inesperado)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: None)

    with TestClient(app) as https:
        respuesta = https.post("/api/v1/optimizar", json={})
    assert respuesta.status_code == 401


@pytest.mark.parametrize("con_empresa, estado", [(True, 403), (False, 422)])
def test_optimizador_legado_respeta_permiso_de_planificacion(monkeypatch, con_empresa, estado):
    monkeypatch.setattr(settings, "entorno", "produccion")
    usuario = SimpleNamespace(
        activo=True, rol=RolUsuario.CHOFER, empresa_id=uuid4() if con_empresa else None
    )
    db = SimpleNamespace(get=lambda modelo, usuario_id: usuario)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    token = crear_token_acceso(uuid4(), usuario.rol.value, usuario.empresa_id)

    with TestClient(app) as https:
        https.cookies.set("token_acceso", token)
        respuesta = https.post("/api/v1/optimizar", json={})
    assert respuesta.status_code == estado


def test_cors_y_cookie_segura(client, monkeypatch):
    monkeypatch.setattr(settings, "entorno", "produccion")
    with TestClient(app, base_url="https://demo.example.org") as https:
        ruta = "/api/v1/auth/registro/chofer-independiente"
        respuesta = https.post(ruta, headers={"Origin": "https://ajeno.example.org"})
        assert respuesta.status_code == 403
        assert "access-control-allow-origin" not in respuesta.headers
        respuesta = https.post(
            ruta,
            headers={"Origin": settings.frontend_url},
            json=payload_chofer("prueba@example.org"),
        )
        assert respuesta.status_code == 201
        assert respuesta.headers["access-control-allow-origin"] == settings.frontend_url
        assert "no-store" in respuesta.headers["cache-control"]
        cookie = respuesta.headers["set-cookie"].lower()
        assert all(valor in cookie for valor in ("secure", "httponly", "samesite=lax"))
        assert https.get("/api/v1/auth/me").status_code == 200
