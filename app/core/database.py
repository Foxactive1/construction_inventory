# app/core/database.py
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.models import Base  # Importa a Base centralizada dos modelos

logger = logging.getLogger(__name__)

DATABASE_URL = settings.DATABASE_URL

if DATABASE_URL.startswith("sqlite"):
    engine_args = {
        "connect_args": {"check_same_thread": False, "timeout": 30},
        "poolclass": NullPool,
    }
else:
    # PostgreSQL: pool padrão com reconexão automática
    engine_args = {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_pre_ping": True,
        "pool_recycle": 3600,
        "pool_timeout": 30,
    }

engine = create_engine(DATABASE_URL, **engine_args)


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite ignores FKs unless asked per connection (pacote 3, item 14)."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
    finally:
        cursor.close()


if DATABASE_URL.startswith("sqlite"):
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)

# Plain sessionmaker (pacote 3, item 18): each request/script creates
# and closes its own Session. scoped_session's thread-local registry
# is unnecessary under FastAPI's threadpool and could leak identity-map
# state between requests sharing a thread.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Cria todas as tabelas (dev/test; produção usa Alembic)."""
    logger.info("Inicializando banco de dados (%s)", DATABASE_URL.split("://", 1)[0])
    try:
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        logger.info("Tabelas criadas/verificadas com sucesso.")
    except Exception:
        logger.exception("Erro ao criar tabelas no banco de dados.")
        raise


def get_db() -> Generator:
    """FastAPI dependency: one Session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator:
    """Context manager fora de endpoints: commit/rollback + close."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
