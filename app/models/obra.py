# app/models/obra.py
from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .usuario import Usuario, ObraUsuario
    from .estoque import Estoque
    from .solicitacao import SolicitacaoMaterial
    from .pedido_compra import PedidoCompra
    from .inventario import ContagemInventario

class StatusObra(str, enum.Enum):
    ATIVA = "ativa"
    PARALISADA = "paralisada"
    CONCLUIDA = "concluida"

class Obra(Base):
    __tablename__ = "obras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(Text)
    endereco: Mapped[Optional[str]] = mapped_column(String(200))
    responsavel_id: Mapped[Optional[int]] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[StatusObra] = mapped_column(SAEnum(StatusObra, name="status_obra"), default=StatusObra.ATIVA, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    responsavel: Mapped[Optional["Usuario"]] = relationship(foreign_keys=[responsavel_id])
    usuarios: Mapped[List["ObraUsuario"]] = relationship(back_populates="obra", cascade="all, delete-orphan")
    estoques: Mapped[List["Estoque"]] = relationship(back_populates="obra")
    solicitacoes: Mapped[List["SolicitacaoMaterial"]] = relationship(back_populates="obra")
    pedidos: Mapped[List["PedidoCompra"]] = relationship(back_populates="obra")
    contagens: Mapped[List["ContagemInventario"]] = relationship(back_populates="obra")