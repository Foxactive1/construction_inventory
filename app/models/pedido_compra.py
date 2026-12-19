# app/models/pedido_compra.py
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .material import Material, Fornecedor
    from .obra import Obra
    from .usuario import Usuario

class StatusPedidoCompra(str, enum.Enum):
    RASCUNHO = "rascunho"
    ENVIADO = "enviado"
    RECEBIDO_PARCIAL = "recebido_parcial"
    RECEBIDO_TOTAL = "recebido_total"
    CANCELADO = "cancelado"

class PedidoCompra(Base):
    __tablename__ = "pedidos_compra"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedores.id", ondelete="RESTRICT"), nullable=False, index=True)
    obra_id: Mapped[Optional[int]] = mapped_column(ForeignKey("obras.id", ondelete="SET NULL"), nullable=True, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[StatusPedidoCompra] = mapped_column(SAEnum(StatusPedidoCompra, name="status_pedido_compra"), default=StatusPedidoCompra.RASCUNHO, nullable=False)
    data_pedido: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    observacao: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    fornecedor: Mapped["Fornecedor"] = relationship(back_populates="pedidos")
    obra: Mapped[Optional["Obra"]] = relationship(back_populates="pedidos")
    usuario: Mapped["Usuario"] = relationship(back_populates="pedidos")  # <-- adicionado back_populates
    itens: Mapped[List["ItemPedidoCompra"]] = relationship(back_populates="pedido", cascade="all, delete-orphan")

class ItemPedidoCompra(Base):
    __tablename__ = "itens_pedido_compra"
    __table_args__ = (
        UniqueConstraint("pedido_id", "material_id", name="uq_item_pedido_material"),
        CheckConstraint("quantidade > 0", name="ck_item_quantidade"),
        CheckConstraint("valor_unitario >= 0", name="ck_item_valor_positivo"),
        CheckConstraint("quantidade_recebida >= 0", name="ck_item_recebida"),
        CheckConstraint("quantidade_recebida <= quantidade", name="ck_item_recebida_limite"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos_compra.id", ondelete="CASCADE"), nullable=False)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    valor_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantidade_recebida: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)

    pedido: Mapped["PedidoCompra"] = relationship(back_populates="itens")
    material: Mapped["Material"] = relationship(back_populates="itens_pedido")