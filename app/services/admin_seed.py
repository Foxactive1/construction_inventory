# app/services/admin_seed.py
"""Seed seguro do administrador + bootstrap no startup.

Item 2 da auditoria de 2026-12-19: o ``seed.py`` antigo quebrava no meio
com commit parcial, sem trava de ambiente, sobrescrevendo dados reais.
Aqui fica só a parte de produção (perfis base + admin), reutilizada por:

- ``seed.py`` (execução manual; dados demo só com ``SEED_DEMO=true``);
- o lifespan da API (``bootstrap_admin_on_startup``), porque o plano
  Free do Render não tem Shell: o ciclo é ligar
  ``SEED_ADMIN_ON_STARTUP=true`` + ``SEED_ADMIN_EMAIL``/
  ``SEED_ADMIN_PASSWORD`` no painel, redeploy, confirmar o login,
  desligar a flag e apagar ``SEED_ADMIN_PASSWORD`` do painel.

Regras do admin (idempotente):

- Sem ``SEED_ADMIN_EMAIL`` explícito não há admin (sem email padrão).
- Usuário inexistente: criado com perfil ``admin``; a senha é obrigatória
  e precisa de pelo menos 12 caracteres.
- Usuário existente: é **promovido** a admin e **reativado**; a senha
  atual é preservada. Só é redefinida com a flag explícita
  ``SEED_ADMIN_RESET_PASSWORD=true`` (também exige >= 12 caracteres).
- Segredo nunca é logado nem incluído em mensagens de erro.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Perfil, Usuario
from app.services.usuario import pwd_context

logger = logging.getLogger("admin_seed")

SENHA_MINIMA = 12
PERFIS_BASE = [
    {"nome": "admin", "descricao": "Administrador do sistema", "permissoes": {"admin": True}},
    {"nome": "gestor", "descricao": "Gestor de obras", "permissoes": {"ler": True, "escrever": True}},
    {"nome": "operador", "descricao": "Operador de estoque", "permissoes": {"ler": True, "escrever": False}},
]

_VERDADEIRO = {"1", "true", "yes", "sim", "on"}


def env_flag(nome: str) -> bool:
    return os.getenv(nome, "").strip().lower() in _VERDADEIRO


def garantir_perfis_base(session: Session) -> dict:
    """Cria os perfis base que faltam; nunca altera os existentes."""
    perfis = {}
    for dados in PERFIS_BASE:
        perfil = session.query(Perfil).filter_by(nome=dados["nome"]).first()
        if perfil is None:
            perfil = Perfil(**dados)
            session.add(perfil)
            session.flush()
            logger.info("Perfil base criado: %s", dados["nome"])
        perfis[dados["nome"]] = perfil
    return perfis


def garantir_admin(
    session: Session,
    email: Optional[str],
    senha: Optional[str] = None,
    reset_senha: bool = False,
) -> tuple[Usuario, str]:
    """Garante o admin de forma idempotente, sem commit (o chamador commita).

    Retorna ``(usuario, resultado)`` com resultado em
    ``criado``/``promovido``/``senha_redefinida``/``ja_admin``.
    Levanta ``RuntimeError`` com mensagem clara em configuração inválida.
    """
    email = (email or "").strip().lower()
    if not email:
        raise RuntimeError(
            "Defina SEED_ADMIN_EMAIL explicitamente (não há email padrão de admin)."
        )

    perfil_admin = garantir_perfis_base(session)["admin"]
    from sqlalchemy import func

    admin = (
        session.query(Usuario)
        .filter(func.lower(Usuario.email) == email)
        .first()
    )

    if admin is None:
        if not senha or len(senha) < SENHA_MINIMA:
            raise RuntimeError(
                f"Defina SEED_ADMIN_PASSWORD com pelo menos {SENHA_MINIMA} "
                "caracteres para criar o administrador."
            )
        admin = Usuario(
            nome="Administrador",
            email=email,
            senha_hash=pwd_context.hash(senha),
            perfil_id=perfil_admin.id,
            ativo=True,
        )
        session.add(admin)
        session.flush()
        logger.info("Administrador criado (%s). Senha não registrada em log.", email)
        return admin, "criado"

    alteracoes = []
    if admin.perfil_id != perfil_admin.id:
        admin.perfil_id = perfil_admin.id
        alteracoes.append("promovido a admin")
    if not admin.ativo:
        admin.ativo = True
        alteracoes.append("reativado")
    if reset_senha:
        if not senha or len(senha) < SENHA_MINIMA:
            raise RuntimeError(
                "SEED_ADMIN_RESET_PASSWORD=true exige SEED_ADMIN_PASSWORD "
                f"com pelo menos {SENHA_MINIMA} caracteres."
            )
        admin.senha_hash = pwd_context.hash(senha)
        alteracoes.append("senha redefinida")
    session.flush()

    if not alteracoes:
        logger.info("Administrador já existe e está ativo (%s); nada alterado.", email)
        return admin, "ja_admin"
    logger.info("Administrador %s: %s.", email, ", ".join(alteracoes))
    if "senha redefinida" in alteracoes:
        return admin, "senha_redefinida"
    return admin, "promovido"


def bootstrap_admin_on_startup(session_factory=None) -> str:
    """Bootstrap do admin no startup da API (Render Free não tem Shell).

    Só age com ``SEED_ADMIN_ON_STARTUP=true``. Decisão documentada:
    falha aqui **não derruba a API** — loga erro alto e segue, para um
    erro de configuração do seed não travar o deploy inteiro (a API
    continua respondendo e o log mostra o que corrigir no painel).
    Retorna o resultado: ``desligado``/``criado``/``promovido``/
    ``senha_redefinida``/``ja_admin``/``erro``.
    """
    if not env_flag("SEED_ADMIN_ON_STARTUP"):
        return "desligado"

    email = os.getenv("SEED_ADMIN_EMAIL", "").strip()
    senha = os.getenv("SEED_ADMIN_PASSWORD", "")
    reset_senha = env_flag("SEED_ADMIN_RESET_PASSWORD")
    if not email or (not senha and reset_senha):
        logger.error(
            "SEED_ADMIN_ON_STARTUP=true mas SEED_ADMIN_EMAIL/"
            "SEED_ADMIN_PASSWORD não estão definidos no painel; "
            "bootstrap do admin ignorado. Defina as variáveis, redeploy, "
            "confirme o login e depois desligue a flag e apague a senha."
        )
        return "erro"

    if session_factory is None:
        from app.core.database import SessionLocal

        session_factory = SessionLocal

    session = session_factory()
    try:
        _admin, resultado = garantir_admin(
            session, email, senha or None, reset_senha=reset_senha
        )
        session.commit()
        logger.info(
            "Bootstrap do admin concluído (%s). Desligue "
            "SEED_ADMIN_ON_STARTUP e apague SEED_ADMIN_PASSWORD do painel "
            "após confirmar o login.",
            resultado,
        )
        return resultado
    except Exception:
        session.rollback()
        logger.exception(
            "Bootstrap do admin falhou; a API segue no ar sem o admin "
            "garantido. Corrija SEED_ADMIN_EMAIL/SEED_ADMIN_PASSWORD "
            "(senha com pelo menos %s caracteres) e redeploy.",
            SENHA_MINIMA,
        )
        return "erro"
    finally:
        session.close()
