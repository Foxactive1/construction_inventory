# app/models/solicitacao.py
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .obra import Obra
    from .usuario import Usuario
    from .material import Material

class StatusSolicitacao(str, enum.Enum):
    PENDENTE = "pendente"
    APROVADA = "aprovada"
    RECUSADA = "recusada"
    ATENDIDA = "atendida"

class SolicitacaoMaterial(Base):
    __tablename__ = "solicitacoes_material"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_solicitacao_quantidade"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id", ondelete="RESTRICT"), nullable=False, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    justificativa: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[StatusSolicitacao] = mapped_column(SAEnum(StatusSolicitacao, name="status_solicitacao"), default=StatusSolicitacao.PENDENTE, nullable=False)
    aprovado_por: Mapped[Optional[int]] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    obra: Mapped["Obra"] = relationship(back_populates="solicitacoes")
    solicitante: Mapped["Usuario"] = relationship(back_populates="solicitacoes", foreign_keys=[usuario_id])
    aprovador: Mapped[Optional["Usuario"]] = relationship(back_populates="aprovacoes_solicitacoes", foreign_keys=[aprovado_por])
    material: Mapped["Material"] = relationship(back_populates="solicitacoes")