# app/models/auditoria.py
from __future__ import annotations

from datetime import datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, JSON, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .usuario import Usuario

class Auditoria(Base):
    __tablename__ = "auditorias"
    __table_args__ = (
        Index("ix_auditoria_entidade", "entidade", "entidade_id"),
        Index("ix_auditoria_data", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[Optional[int]] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True)
    acao: Mapped[str] = mapped_column(String(100), nullable=False)
    entidade: Mapped[str] = mapped_column(String(100), nullable=False)
    entidade_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    dados_antes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    dados_depois: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    usuario: Mapped[Optional["Usuario"]] = relationship()