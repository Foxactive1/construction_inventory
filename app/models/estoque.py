# app/models/estoque.py
from __future__ import annotations

import enum
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .obra import Obra
    from .material import Material
    from .usuario import Usuario

class TipoMovimentacao(str, enum.Enum):
    ENTRADA = "entrada"
    SAIDA = "saida"
    TRANSFERENCIA_ENTRADA = "transferencia_entrada"
    TRANSFERENCIA_SAIDA = "transferencia_saida"
    AJUSTE_INVENTARIO = "ajuste_inventario"

class Estoque(Base):
    __tablename__ = "estoques"
    __table_args__ = (
        UniqueConstraint("obra_id", "material_id", name="uq_estoque_obra_material"),
        Index("ix_estoque_obra", "obra_id"),
        Index("ix_estoque_material", "material_id"),
        CheckConstraint("quantidade >= 0", name="ck_estoque_quantidade_positiva"),
        CheckConstraint("custo_medio >= 0", name="ck_estoque_custo_medio_positivo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id", ondelete="RESTRICT"), nullable=False)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id", ondelete="RESTRICT"), nullable=False)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    custo_medio: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    obra: Mapped["Obra"] = relationship(back_populates="estoques")
    material: Mapped["Material"] = relationship(back_populates="estoques")
    movimentacoes: Mapped[List["MovimentacaoEstoque"]] = relationship(back_populates="estoque", cascade="all, delete-orphan")

class MovimentacaoEstoque(Base):
    __tablename__ = "movimentacoes_estoque"
    __table_args__ = (
        Index("ix_mov_estoque_data", "estoque_id", "created_at"),
        CheckConstraint("quantidade > 0", name="ck_mov_quantidade_positiva"),
        CheckConstraint("valor_unitario IS NULL OR valor_unitario >= 0", name="ck_mov_valor_positivo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    estoque_id: Mapped[int] = mapped_column(ForeignKey("estoques.id", ondelete="CASCADE"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    tipo: Mapped[TipoMovimentacao] = mapped_column(SAEnum(TipoMovimentacao, name="tipo_movimentacao"), nullable=False)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    valor_unitario: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    documento: Mapped[Optional[str]] = mapped_column(String(100))
    observacao: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    estoque: Mapped["Estoque"] = relationship(back_populates="movimentacoes")
    usuario: Mapped["Usuario"] = relationship(back_populates="movimentacoes")

    # Derived from the ledger row's estoque so API responses can keep the
    # obra_id/material_id contract without duplicating columns here.
    @property
    def obra_id(self) -> Optional[int]:
        return self.estoque.obra_id if self.estoque is not None else None

    @property
    def material_id(self) -> Optional[int]:
        return self.estoque.material_id if self.estoque is not None else None