# app/core/database.py
from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.pool import NullPool

from app.models import Base  # Importa a Base centralizada dos modelos

# -----------------------------------------------------------------------------
# Carregar variáveis de ambiente do arquivo .env (se existir)
# -----------------------------------------------------------------------------
load_dotenv('.env')

# -----------------------------------------------------------------------------
# Configuração de logging
# -----------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Configuração da URL do banco de dados
# -----------------------------------------------------------------------------
from app.core.config import settings

DATABASE_URL = settings.DATABASE_URL

# -----------------------------------------------------------------------------
# Engine e Session (com scoped_session para segurança em multi-thread)
# -----------------------------------------------------------------------------
if DATABASE_URL.startswith("sqlite"):
    # SQLite: necessário para uso em múltiplas threads (Streamlit)
    engine_args = {
        "connect_args": {"check_same_thread": False},
        "poolclass": NullPool,  # Evita pool para SQLite (cada conexão é independente)
    }
else:
    # PostgreSQL ou outros bancos: pool padrão com reconexão automática
    engine_args = {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_pre_ping": True,   # Verifica se a conexão está ativa antes de usar
        "pool_recycle": 3600,    # Recicla conexões após 1 hora (evita timeouts)
        "pool_timeout": 30,      # Tempo máximo para obter conexão do pool
    }

engine = create_engine(DATABASE_URL, **engine_args)

# Fábrica de sessões com escopo por thread (importante para Streamlit)
SessionLocal = scoped_session(
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
)

# -----------------------------------------------------------------------------
# Funções auxiliares
# -----------------------------------------------------------------------------

def init_db() -> None:
    """
    Cria todas as tabelas no banco de dados.
    Deve ser chamado na inicialização da aplicação (startup event).
    """
    logger.info("Inicializando banco de dados (%s)", DATABASE_URL.split("://", 1)[0])
    try:
        # Importa todos os modelos para garantir que estejam registrados na Base.metadata
        import app.models  # noqa: F401
        Base.metadata.create_all(bind=engine)
        logger.info("Tabelas criadas/verificadas com sucesso.")
    except Exception as e:
        logger.exception("Erro ao criar tabelas no banco de dados.")
        raise


def get_db() -> Generator:
    """
    Dependência FastAPI para fornecer uma sessão de banco de dados por requisição.
    Deve ser usada com Depends(get_db) nos endpoints.
    A sessão é removida do escopo da thread automaticamente ao final.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        # Remove a sessão do registro da thread e devolve a conexão ao pool
        SessionLocal.remove()


@contextmanager
def session_scope() -> Generator:
    """
    Context manager para uso fora de endpoints (scripts, testes, tarefas).
    Garante commit/rollback automático e limpeza da sessão thread-local.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        # Importante: remove a sessão da thread para evitar vazamentos
        SessionLocal.remove()