"""Centralized, environment-driven application settings.

Fail-closed rules (audit 2026-12-19, pacote 3):

- ``ENVIRONMENT`` must be one of ``development``/``dev``, ``test`` or
  ``production``/``prod``. Any other value (typo included) raises in
  :meth:`Settings.validate` instead of silently skipping the
  production checks. Unset means explicit local development.
- Production requires an explicitly configured PostgreSQL
  ``DATABASE_URL`` (no ephemeral SQLite fallback), a strong
  ``SECRET_KEY`` (not a placeholder), explicit ``CORS_ORIGINS``
  without ``*``, a whitelisted JWT algorithm and a sane token TTL.
- Development keeps explicit local defaults (SQLite file, localhost
  CORS origins) so running locally stays one command.
"""
import os
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()

_ENVIRONMENT_ALIASES = {
    "development": "development",
    "dev": "development",
    "test": "test",
    "testing": "test",
    "production": "production",
    "prod": "production",
}

ALLOWED_ALGORITHMS = {"HS256", "HS384", "HS512"}

# Access-token TTL bounds (minutes): at least 1, at most 24h.
ACCESS_TOKEN_MIN_MINUTES = 1
ACCESS_TOKEN_MAX_MINUTES = 24 * 60

_PLACEHOLDER_SECRETS = {
    "dev-secret-key-change-me",
    "replace-with-a-random-secret-at-least-32-characters",
    "change-me",
    "secret",
}


def _csv_env(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise RuntimeError(f"{name} deve ser um número inteiro; recebido: {raw!r}.") from None


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "sim", "on"}


def normalize_database_url(url: str) -> str:
    """Accept common paste formats for DATABASE_URL.

    Hosting panels (Render/Neon) invite copy mistakes: surrounding quotes,
    a leading ``psql`` command, a ``DATABASE_URL=`` prefix, or the legacy
    ``postgres://`` scheme that SQLAlchemy 2 no longer accepts.
    """
    value = (url or "").strip()
    if value.startswith("DATABASE_URL="):
        value = value.split("=", 1)[1].strip()
    if value.lower().startswith("psql "):
        value = value[5:].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1].strip()
    # SQLAlchemy 2.1 defaults postgresql:// to the psycopg (v3) driver;
    # this project ships psycopg2-binary, so name the driver explicitly.
    for scheme in ("postgres://", "postgresql://"):
        if value.startswith(scheme):
            value = "postgresql+psycopg2://" + value[len(scheme):]
            break
    return value


class Settings:
    """Settings snapshot read from the environment at construction.

    Reading in ``__init__`` (instead of class attributes) lets tests and
    tooling build a fresh snapshot after changing the environment.
    """

    def __init__(self) -> None:
        self.ENVIRONMENT_CONFIGURED = bool(os.getenv("ENVIRONMENT", "").strip())
        raw_environment = os.getenv("ENVIRONMENT", "development").strip().lower()
        self.ENVIRONMENT_RAW = raw_environment
        self.ENVIRONMENT = _ENVIRONMENT_ALIASES.get(raw_environment, raw_environment)
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()
        self.DATABASE_URL_CONFIGURED = bool(os.getenv("DATABASE_URL", "").strip())
        self.DATABASE_URL = normalize_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./construction_inventory.db")
        )
        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
        self.ALGORITHM = os.getenv("ALGORITHM", "HS256").strip()
        self.ACCESS_TOKEN_EXPIRE_MINUTES = _int_env("ACCESS_TOKEN_EXPIRE_MINUTES", 15)
        self.REFRESH_TOKEN_EXPIRE_DAYS = _int_env("REFRESH_TOKEN_EXPIRE_DAYS", 7)
        self.CORS_ORIGINS = _csv_env(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:3000,http://127.0.0.1:3000",
        )
        self.CORS_ORIGINS_CONFIGURED = bool(os.getenv("CORS_ORIGINS", "").strip())
        self.SMTP_HOST = os.getenv("SMTP_HOST", "")
        self.SMTP_PORT = _int_env("SMTP_PORT", 587)
        self.SMTP_USER = os.getenv("SMTP_USER", "")
        self.SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
        self.SMTP_FROM = os.getenv("SMTP_FROM", "")
        self.BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
        self.LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4")
        self.UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
        # Login rate limit (see app/core/rate_limit.py): failed attempts
        # per (IP, email) inside the window before HTTP 429.
        self.LOGIN_MAX_FAILURES = _int_env("LOGIN_MAX_FAILURES", 10)
        self.LOGIN_WINDOW_SECONDS = _int_env("LOGIN_WINDOW_SECONDS", 300)
        # Only enable behind a trusted reverse proxy that overwrites
        # X-Forwarded-For; otherwise the header is client-spoofable.
        self.TRUST_PROXY_HEADERS = _bool_env("TRUST_PROXY_HEADERS", False)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT in {"production", "prod"}

    def validate(self) -> None:
        """Raise RuntimeError on any unsafe/unknown configuration.

        Called at startup (lifespan). Unknown ENVIRONMENT values fail
        loudly in every context: a typo must never downgrade a
        production deploy to development rules.
        """
        environment = _ENVIRONMENT_ALIASES.get(self.ENVIRONMENT, self.ENVIRONMENT)
        if environment not in {"development", "test", "production"}:
            raise RuntimeError(
                f"ENVIRONMENT inválido: {self.ENVIRONMENT!r}. "
                "Valores aceitos: development, test, production."
            )
        if (
            not getattr(self, "ENVIRONMENT_CONFIGURED", True)
            and self.DATABASE_URL.startswith("postgresql")
            and not any(host in self.DATABASE_URL for host in ("localhost", "127.0.0.1"))
        ):
            # Remote Postgres without an explicit ENVIRONMENT smells
            # like a production deploy that forgot the variable:
            # fail loudly instead of serving with development rules.
            raise RuntimeError(
                "ENVIRONMENT não definido com DATABASE_URL PostgreSQL remota; "
                "defina ENVIRONMENT=production (ou development/test) explicitamente."
            )
        if self.ALGORITHM not in ALLOWED_ALGORITHMS:
            raise RuntimeError(
                f"ALGORITHM não permitido: {self.ALGORITHM!r}. "
                f"Valores aceitos: {sorted(ALLOWED_ALGORITHMS)}."
            )
        if not (ACCESS_TOKEN_MIN_MINUTES <= self.ACCESS_TOKEN_EXPIRE_MINUTES <= ACCESS_TOKEN_MAX_MINUTES):
            raise RuntimeError(
                "ACCESS_TOKEN_EXPIRE_MINUTES fora do intervalo seguro "
                f"({ACCESS_TOKEN_MIN_MINUTES}–{ACCESS_TOKEN_MAX_MINUTES} minutos): "
                f"{self.ACCESS_TOKEN_EXPIRE_MINUTES}."
            )
        if not (1 <= self.REFRESH_TOKEN_EXPIRE_DAYS <= 90):
            raise RuntimeError(
                "REFRESH_TOKEN_EXPIRE_DAYS fora do intervalo seguro (1–90 dias): "
                f"{self.REFRESH_TOKEN_EXPIRE_DAYS}."
            )
        if not (1 <= self.LOGIN_MAX_FAILURES <= 100):
            raise RuntimeError("LOGIN_MAX_FAILURES deve estar entre 1 e 100.")
        if not (10 <= self.LOGIN_WINDOW_SECONDS <= 3600):
            raise RuntimeError("LOGIN_WINDOW_SECONDS deve estar entre 10 e 3600.")
        if "*" in self.CORS_ORIGINS:
            raise RuntimeError(
                "CORS_ORIGINS=* é proibido (a API usa credenciais); "
                "liste as origens explicitamente."
            )
        for origin in self.CORS_ORIGINS:
            parsed = urlparse(origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise RuntimeError(f"Origem CORS inválida: {origin!r}.")

        if self.is_production:
            if len(self.SECRET_KEY) < 32 or self.SECRET_KEY in _PLACEHOLDER_SECRETS:
                raise RuntimeError(
                    "SECRET_KEY deve possuir ao menos 32 caracteres em produção "
                    "e não pode ser um valor placeholder."
                )
            if not self.DATABASE_URL_CONFIGURED:
                raise RuntimeError(
                    "DATABASE_URL deve ser configurada explicitamente em produção "
                    "(sem fallback para SQLite efêmero)."
                )
            if not self.DATABASE_URL.startswith("postgresql"):
                raise RuntimeError(
                    "Em produção DATABASE_URL deve ser PostgreSQL; "
                    f"recebido esquema: {self.DATABASE_URL.split(':', 1)[0]!r}."
                )
            if not self.CORS_ORIGINS or not self.CORS_ORIGINS_CONFIGURED:
                raise RuntimeError("Configure CORS_ORIGINS explicitamente em produção.")


settings = Settings()
