"""Centralized, environment-driven application settings."""
import os
from dotenv import load_dotenv

load_dotenv()


def _csv_env(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


class Settings:
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./construction_inventory.db")
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    CORS_ORIGINS = _csv_env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000")
    CORS_ORIGINS_CONFIGURED = bool(os.getenv("CORS_ORIGINS", "").strip())
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM = os.getenv("SMTP_FROM", "")
    BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4")
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT in {"production", "prod"}

    def validate(self) -> None:
        if self.is_production:
            if len(self.SECRET_KEY) < 32:
                raise RuntimeError("SECRET_KEY deve possuir ao menos 32 caracteres em produção.")
            if not self.CORS_ORIGINS or not self.CORS_ORIGINS_CONFIGURED:
                raise RuntimeError("Configure CORS_ORIGINS explicitamente em produção.")
            if self.SECRET_KEY == "dev-secret-key-change-me":
                raise RuntimeError("SECRET_KEY insegura: configure uma chave exclusiva.")


settings = Settings()
