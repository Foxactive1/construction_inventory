# app/models/pedido_compra.py
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, Text, func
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
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedores.id"), nullable=False)
    obra_id: Mapped[Optional[int]] = mapped_column(ForeignKey("obras.id"), nullable=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    status: Mapped[StatusPedidoCompra] = mapped_column(SAEnum(StatusPedidoCompra, name="status_pedido_compra"), default=StatusPedidoCompra.RASCUNHO)
    data_pedido: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    observacao: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    fornecedor: Mapped["Fornecedor"] = relationship(back_populates="pedidos")
    obra: Mapped[Optional["Obra"]] = relationship(back_populates="pedidos")
    usuario: Mapped["Usuario"] = relationship(back_populates="pedidos")  # <-- adicionado back_populates
    itens: Mapped[List["ItemPedidoCompra"]] = relationship(back_populates="pedido")

class ItemPedidoCompra(Base):
    __tablename__ = "itens_pedido_compra"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_item_quantidade"),
        CheckConstraint("quantidade_recebida >= 0", name="ck_item_recebida"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos_compra.id"), nullable=False)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id"), nullable=False)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    valor_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantidade_recebida: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)

    pedido: Mapped["PedidoCompra"] = relationship(back_populates="itens")
    material: Mapped["Material"] = relationship(back_populates="itens_pedido")