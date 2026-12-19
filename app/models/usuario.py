# app/models/usuario.py
from __future__ import annotations

from datetime import datetime
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, JSON, UniqueConstraint, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .obra import Obra, ObraUsuario
    from .estoque import MovimentacaoEstoque
    from .solicitacao import SolicitacaoMaterial
    from .inventario import ContagemInventario
    from .pedido_compra import PedidoCompra

class Perfil(Base):
    __tablename__ = "perfis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(String(200))
    permissoes: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    usuarios: Mapped[List["Usuario"]] = relationship(back_populates="perfil")

class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    perfil_id: Mapped[int] = mapped_column(ForeignKey("perfis.id", ondelete="RESTRICT"), nullable=False, index=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    perfil: Mapped["Perfil"] = relationship(back_populates="usuarios")
    obras: Mapped[List["ObraUsuario"]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    movimentacoes: Mapped[List["MovimentacaoEstoque"]] = relationship(back_populates="usuario")
    pedidos: Mapped[List["PedidoCompra"]] = relationship(back_populates="usuario")  # NOVO

    solicitacoes: Mapped[List["SolicitacaoMaterial"]] = relationship(
        back_populates="solicitante",
        foreign_keys="SolicitacaoMaterial.usuario_id"
    )
    aprovacoes_solicitacoes: Mapped[List["SolicitacaoMaterial"]] = relationship(
        back_populates="aprovador",
        foreign_keys="SolicitacaoMaterial.aprovado_por"
    )

    contagens: Mapped[List["ContagemInventario"]] = relationship(back_populates="usuario")

class ObraUsuario(Base):
    __tablename__ = "obras_usuarios"
    __table_args__ = (
        UniqueConstraint("obra_id", "usuario_id", name="uq_obra_usuario"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id", ondelete="CASCADE"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True)
    papel: Mapped[Optional[str]] = mapped_column(String(50))

    obra: Mapped["Obra"] = relationship(back_populates="usuarios")
    usuario: Mapped["Usuario"] = relationship(back_populates="obras")