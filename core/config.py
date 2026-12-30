from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    # str_strip_whitespace: un valor pegado en el panel del host con un salto de línea de más
    # (ej. GOOGLE_CLIENT_ID) rompería el login sin ningún error visible.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )

    entorno: Literal["desarrollo", "produccion"] = "desarrollo"  # "desarrollo" | "produccion"
    frontend_url: str = "http://localhost:5174"

    osrm_base_url: str = "https://router.project-osrm.org"
    solver_time_limit_segundos: int = Field(default=5, ge=1)
    nominatim_base_url: str = "https://nominatim.openstreetmap.org"

    geocoding_provider: Literal["geoapify", "nominatim"] = "nominatim"
    geoapify_api_key: str = Field(default="", repr=False)
    geoapify_daily_limit: int = Field(default=1200, ge=1, le=1200)
    osrm_public_demo: bool = False
    database_url_direct: str = Field(default="", repr=False)
    database_url: str = Field(repr=False)
    jwt_secret_key: str = Field(min_length=1, repr=False)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080  # 7 días

    # Login con Google: sin client_id y client_secret la función queda deshabilitada.
    google_client_id: str | None = None
    google_client_secret: str | None = Field(default=None, repr=False)
    google_redirect_uri: str = ""
    google_timeout_segundos: float = 10

    @property
    def google_habilitado(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @model_validator(mode="after")
    def _redirect_uri_por_defecto(self) -> "Settings":
        # En producción la API comparte origin con el frontend; en desarrollo (API en :8000)
        # hay que configurar GOOGLE_REDIRECT_URI explícitamente.
        if not self.google_redirect_uri:
            self.google_redirect_uri = f"{self.frontend_url}/api/v1/auth/google/callback"
        if self.entorno == "produccion":
            origen = urlsplit(self.frontend_url)
            if (
                origen.scheme != "https"
                or not origen.hostname
                or origen.hostname in {"localhost", "127.0.0.1", "::1"}
                or "*" in origen.netloc
                or origen.username is not None
                or self.frontend_url != f"https://{origen.netloc}"
            ):
                raise ValueError("FRONTEND_URL debe ser un único origen HTTPS sin barra final")
            if len(self.jwt_secret_key) < 32 or len(set(self.jwt_secret_key)) < 8:
                raise ValueError("Generá JWT_SECRET_KEY aleatoria de al menos 32 caracteres")
            if self.jwt_algorithm != "HS256" or self.jwt_expire_minutes <= 0:
                raise ValueError("Revisá algoritmo y vigencia del JWT")
            if bool(self.google_client_id) != bool(self.google_client_secret):
                raise ValueError("Faltan credenciales de Google")
            if self.google_habilitado and self.google_redirect_uri != (
                f"{self.frontend_url}/api/v1/auth/google/callback"
            ):
                raise ValueError("El callback de Google debe pasar por el frontend")
            db = make_url(self.database_url)
            directa = make_url(self.database_url_direct or self.database_url)
            if (db.host or "").endswith(".neon.tech"):
                if not self.database_url_direct or "-pooler." in (directa.host or ""):
                    raise ValueError("Neon requiere DATABASE_URL_DIRECT para Alembic")
                if (db.host.replace("-pooler.", "."), db.database) != (
                    directa.host,
                    directa.database,
                ):
                    raise ValueError("Las dos conexiones de Neon deben apuntar a la misma base")
                if any(
                    u.query.get("sslmode") not in ("require", "verify-ca", "verify-full")
                    for u in (db, directa)
                ):
                    raise ValueError("Ambas conexiones Neon requieren TLS")
            servicios = [self.osrm_base_url]
            if self.geocoding_provider == "nominatim":
                servicios.append(self.nominatim_base_url)
            for url in servicios:
                servicio = urlsplit(url)
                host = servicio.hostname or ""
                if not host or servicio.username or servicio.query or servicio.fragment:
                    raise ValueError("Revisá las URL de los servicios de mapas")
                if host == "nominatim.openstreetmap.org":
                    raise ValueError("Nominatim público no admite autocompletado")
                if host in {"router.project-osrm.org", "routing.openstreetmap.de"} and (
                    not self.osrm_public_demo or url != "https://router.project-osrm.org"
                ):
                    raise ValueError("Autorizá la demo y usá https://router.project-osrm.org")
                if servicio.scheme != "https" and not (
                    servicio.scheme == "http" and host.endswith(".railway.internal")
                ):
                    raise ValueError("Usá HTTPS o la red privada de Railway")
        return self

    @field_validator("osrm_base_url", "nominatim_base_url")
    @classmethod
    def _sin_barra_final(cls, valor: str) -> str:
        return valor.rstrip("/")

    @field_validator("database_url", "database_url_direct")
    @classmethod
    def _usar_driver_psycopg(cls, valor: str) -> str:
        # Railway (y otros hosts) entregan postgresql:// o postgres://; SQLAlchemy necesita el driver explícito.
        for prefijo in ("postgres://", "postgresql://"):
            if valor.startswith(prefijo):
                return "postgresql+psycopg://" + valor.removeprefix(prefijo)
        return valor


@lru_cache
def obtener_settings() -> Settings:
    return Settings()


settings = obtener_settings()
