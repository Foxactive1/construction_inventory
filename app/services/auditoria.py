# app/services/auditoria.py
"""Auditoria de operações (item 3 da auditoria de 2026-12-19).

Antes este serviço gravava campos que o model não tem
(``dados_anteriores``/``dados_novos``/``ip_address``/``user_agent``) e não
tinha nenhum chamador: a tabela ``auditorias`` ficava sempre vazia.

Contrato atual, alinhado ao model ``Auditoria``
(``dados_antes``/``dados_depois``/``ip``):

- ``registrar_auditoria(db, ...)`` adiciona o registro à sessão **sem
  commit próprio**: ele entra na mesma transação da operação principal,
  então operação e auditoria são gravadas (ou revertidas) juntas.
- A gravação é *best-effort*: roda dentro de um SAVEPOINT e qualquer
  falha é logada e engolida — auditoria nunca quebra a operação
  principal. O preço dessa escolha: se a auditoria falhar, a operação
  segue sem registro (o erro fica no log da aplicação).
- O usuário responsável vem do parâmetro ``usuario_id`` quando o service
  o conhece (transições) ou do contexto da requisição
  (``definir_usuario_auditoria``, chamado em ``get_current_user``) para
  o CRUD genérico do ``BaseService``.
- Snapshots nunca incluem segredos (``senha``, ``senha_hash``, tokens).
"""
from __future__ import annotations

import enum
import logging
from contextvars import ContextVar
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Auditoria
from app.schemas import AuditoriaCreate
from app.services.base import BaseService
from app.services.exceptions import ValidationError

logger = logging.getLogger("auditoria")

_CAMPOS_SENSIVEIS = {"senha", "senha_hash", "password", "token", "access_token", "refresh_token"}
_MAX_TEXTO = 500

_usuario_atual: ContextVar[Optional[int]] = ContextVar(
    "auditoria_usuario_id", default=None
)


def definir_usuario_auditoria(usuario_id: Optional[int]) -> None:
    """Registra quem está operando na requisição atual (deps.get_current_user)."""
    _usuario_atual.set(usuario_id)


def usuario_auditoria_atual() -> Optional[int]:
    return _usuario_atual.get()


def _json_seguro(valor):
    if valor is None or isinstance(valor, (bool, int, float)):
        return valor
    if isinstance(valor, enum.Enum):
        return str(valor.value)
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {
            str(chave): _json_seguro(item)
            for chave, item in valor.items()
            if str(chave).lower() not in _CAMPOS_SENSIVEIS
        }
    if isinstance(valor, (list, tuple, set)):
        return [_json_seguro(item) for item in valor]
    texto = str(valor)
    return texto[:_MAX_TEXTO]


def snapshot(obj) -> Optional[dict]:
    """Foto JSON-segura das colunas de um model, sem campos sensíveis."""
    if obj is None:
        return None
    dados = {}
    for coluna in obj.__table__.columns:
        if coluna.name in _CAMPOS_SENSIVEIS:
            continue
        dados[coluna.name] = _json_seguro(getattr(obj, coluna.name, None))
    return dados


def registrar_auditoria(
    db: Session,
    *,
    entidade: str,
    entidade_id,
    acao: str,
    usuario_id: Optional[int] = None,
    dados_antes: Optional[dict] = None,
    dados_depois: Optional[dict] = None,
    ip: Optional[str] = None,
) -> Optional[Auditoria]:
    """Adiciona um registro de auditoria à transação atual (sem commit).

    Best-effort: nunca levanta exceção. Em caso de falha, desfaz só o
    SAVEPOINT da auditoria, loga o erro e retorna ``None``; a operação
    principal segue normalmente.
    """
    try:
        if not entidade or not str(entidade).strip():
            raise ValidationError("Entidade é obrigatória para auditoria.")
        if not acao or not str(acao).strip():
            raise ValidationError("Ação é obrigatória para auditoria.")
        registro = Auditoria(
            entidade=str(entidade).strip()[:100],
            entidade_id=None if entidade_id is None else str(entidade_id)[:50],
            acao=str(acao).strip().upper()[:100],
            usuario_id=usuario_id if usuario_id is not None else _usuario_atual.get(),
            dados_antes=_json_seguro(dados_antes) if dados_antes else None,
            dados_depois=_json_seguro(dados_depois) if dados_depois else None,
            ip=ip[:45] if ip else None,
        )
        with db.begin_nested():
            db.add(registro)
            db.flush()
        return registro
    except Exception:
        logger.exception(
            "Falha ao registrar auditoria (entidade=%s acao=%s); "
            "operação principal segue sem registro.",
            entidade,
            acao,
        )
        return None


class AuditoriaService(BaseService[Auditoria, AuditoriaCreate, None]):
    """
    Serviço de leitura de auditoria.
    Criação manual via API continua bloqueada: registros nascem apenas
    dos chamadores internos (``registrar``/``registrar_auditoria``).
    """

    def __init__(self, db: Session):
        super().__init__(Auditoria, db)

    def registrar(
        self,
        entidade: str,
        entidade_id,
        acao: str,
        usuario_id: int = None,
        dados_antes: dict = None,
        dados_depois: dict = None,
        ip: str = None,
        commit: bool = False,
        # Aliases do contrato antigo (pré-auditoria), aceitos por compatibilidade.
        dados_anteriores: dict = None,
        dados_novos: dict = None,
        ip_address: str = None,
        user_agent: str = None,
    ) -> Optional[Auditoria]:
        """Registra uma ação de auditoria. Nunca quebra o chamador.

        Por padrão não commita: o registro entra na transação da operação
        principal. Passe ``commit=True`` apenas fora de uma operação
        (ex.: script avulso) para gravar imediatamente.
        """
        registro = registrar_auditoria(
            self.db,
            entidade=entidade,
            entidade_id=entidade_id,
            acao=acao,
            usuario_id=usuario_id,
            dados_antes=dados_antes if dados_antes is not None else dados_anteriores,
            dados_depois=dados_depois if dados_depois is not None else dados_novos,
            ip=ip if ip is not None else ip_address,
        )
        if registro is not None and commit:
            try:
                self.db.commit()
                self.db.refresh(registro)
            except Exception:
                self.db.rollback()
                logger.exception("Falha ao commitar registro de auditoria.")
                return None
        return registro

    def list_by_entidade(
        self, entidade: str, entidade_id: str = None, skip: int = 0, limit: int = 100
    ):
        """Lista auditorias por entidade, mais recentes primeiro."""
        skip = max(skip, 0)
        limit = min(max(limit, 1), 1000)
        query = self.db.query(self.model).filter(self.model.entidade == entidade)
        if entidade_id:
            query = query.filter(self.model.entidade_id == str(entidade_id))
        return (
            query.order_by(self.model.created_at.desc(), self.model.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    # SOBRESCREVE create do BaseService para BLOQUEAR criação manual
    def create(self, data) -> None:
        raise ValidationError(
            "Criação manual de logs de auditoria não permitida. "
            "Use o método registrar() do serviço."
        )

    # SOBRESCREVE update do BaseService para BLOQUEAR alteração
    def update(self, id: int, data) -> None:
        raise ValidationError("Logs de auditoria são imutáveis.")

    # SOBRESCREVE delete do BaseService para BLOQUEAR remoção
    def delete(self, id: int) -> None:
        raise ValidationError("Logs de auditoria são imutáveis e não podem ser removidos.")
