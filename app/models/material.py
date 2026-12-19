# app/models/material.py
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .estoque import Estoque
    from .solicitacao import SolicitacaoMaterial
    from .pedido_compra import ItemPedidoCompra
    from .inventario import ItemContagemInventario

class CategoriaMaterial(Base):
    __tablename__ = "categorias_material"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)

    materiais: Mapped[List["Material"]] = relationship(back_populates="categoria")

class UnidadeMedida(Base):
    __tablename__ = "unidades_medida"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sigla: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(String(100))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)

    materiais: Mapped[List["Material"]] = relationship(back_populates="unidade")

class Material(Base):
    __tablename__ = "materiais"
    __table_args__ = (
        CheckConstraint("estoque_minimo >= 0", name="ck_material_estoque_minimo"),
        CheckConstraint("estoque_maximo >= 0", name="ck_material_estoque_maximo"),
        CheckConstraint("custo_medio >= 0", name="ck_material_custo_medio"),
        # estoque_maximo = 0 means "no ceiling".
        CheckConstraint("estoque_maximo = 0 OR estoque_minimo <= estoque_maximo", name="ck_material_minimo_maximo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    descricao: Mapped[Optional[str]] = mapped_column(Text)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias_material.id", ondelete="RESTRICT"), nullable=False, index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades_medida.id", ondelete="RESTRICT"), nullable=False, index=True)
    estoque_minimo: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    estoque_maximo: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    custo_medio: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    categoria: Mapped["CategoriaMaterial"] = relationship(back_populates="materiais")
    unidade: Mapped["UnidadeMedida"] = relationship(back_populates="materiais")
    estoques: Mapped[List["Estoque"]] = relationship(back_populates="material")
    itens_pedido: Mapped[List["ItemPedidoCompra"]] = relationship(back_populates="material")
    solicitacoes: Mapped[List["SolicitacaoMaterial"]] = relationship(back_populates="material")
    itens_contagem: Mapped[List["ItemContagemInventario"]] = relationship(back_populates="material")

class Fornecedor(Base):
    __tablename__ = "fornecedores"
    __table_args__ = (
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(150), nullable=False)
    cnpj: Mapped[str] = mapped_column(String(18), unique=True, nullable=False)
    contato: Mapped[Optional[str]] = mapped_column(String(100))
    telefone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(150))
    endereco: Mapped[Optional[str]] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    pedidos: Mapped[List["PedidoCompra"]] = relationship(back_populates="fornecedor")