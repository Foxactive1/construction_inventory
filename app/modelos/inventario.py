# app/models/inventario.py
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .obra import Obra
    from .usuario import Usuario
    from .material import Material

class StatusContagem(str, enum.Enum):
    ABERTA = "aberta"
    EM_ANDAMENTO = "em_andamento"
    FINALIZADA = "finalizada"
    APROVADA = "aprovada"
    CANCELADA = "cancelada"

class ContagemInventario(Base):
    __tablename__ = "contagens_inventario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    status: Mapped[StatusContagem] = mapped_column(SAEnum(StatusContagem, name="status_contagem"), default=StatusContagem.ABERTA)
    data_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    data_fim: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    observacao: Mapped[Optional[str]] = mapped_column(Text)

    obra: Mapped["Obra"] = relationship(back_populates="contagens")
    usuario: Mapped["Usuario"] = relationship(back_populates="contagens")
    itens: Mapped[List["ItemContagemInventario"]] = relationship(back_populates="contagem")

class ItemContagemInventario(Base):
    __tablename__ = "itens_contagem_inventario"
    __table_args__ = (
        CheckConstraint("quantidade_sistema >= 0", name="ck_item_contagem_sistema"),
        CheckConstraint("quantidade_contada >= 0", name="ck_item_contagem_contada"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contagem_id: Mapped[int] = mapped_column(ForeignKey("contagens_inventario.id"), nullable=False)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id"), nullable=False)
    quantidade_sistema: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantidade_contada: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    diferenca: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    contagem: Mapped["ContagemInventario"] = relationship(back_populates="itens")
    material: Mapped["Material"] = relationship(back_populates="itens_contagem")