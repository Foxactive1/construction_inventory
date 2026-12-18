# app/schemas/material.py
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


# Categoria
class CategoriaMaterialBase(BaseModel):
    nome: str = Field(..., max_length=80)
    descricao: Optional[str] = Field(None, max_length=200)


class CategoriaMaterialCreate(CategoriaMaterialBase):
    pass


class CategoriaMaterialUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=80)
    descricao: Optional[str] = Field(None, max_length=200)


class CategoriaMaterialResponse(CategoriaMaterialBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# Unidade
class UnidadeMedidaBase(BaseModel):
    sigla: str = Field(..., max_length=10)
    descricao: Optional[str] = Field(None, max_length=100)


class UnidadeMedidaCreate(UnidadeMedidaBase):
    pass


class UnidadeMedidaUpdate(BaseModel):
    sigla: Optional[str] = Field(None, max_length=10)
    descricao: Optional[str] = Field(None, max_length=100)


class UnidadeMedidaResponse(UnidadeMedidaBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# Material
class MaterialBase(BaseModel):
    codigo: str = Field(..., max_length=30)
    nome: str = Field(..., max_length=100)
    descricao: Optional[str] = None
    categoria_id: int
    unidade_id: int
    estoque_minimo: Decimal = Field(default=Decimal(0), ge=0)
    estoque_maximo: Decimal = Field(default=Decimal(0), ge=0)
    custo_medio: Decimal = Field(default=Decimal(0), ge=0)
    ativo: bool = True


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(BaseModel):
    codigo: Optional[str] = Field(None, max_length=30)
    nome: Optional[str] = Field(None, max_length=100)
    descricao: Optional[str] = None
    categoria_id: Optional[int] = None
    unidade_id: Optional[int] = None
    estoque_minimo: Optional[Decimal] = Field(None, ge=0)
    estoque_maximo: Optional[Decimal] = Field(None, ge=0)
    custo_medio: Optional[Decimal] = Field(None, ge=0)
    ativo: Optional[bool] = None


class MaterialResponse(MaterialBase):
    id: int
    created_at: datetime
    updated_at: datetime
    # aninhamentos opcionais
    categoria: Optional[CategoriaMaterialResponse] = None
    unidade: Optional[UnidadeMedidaResponse] = None
    model_config = ConfigDict(from_attributes=True)


# Fornecedor
class FornecedorBase(BaseModel):
    razao_social: str = Field(..., max_length=150)
    cnpj: str = Field(..., max_length=18)
    contato: Optional[str] = Field(None, max_length=100)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=150)
    endereco: Optional[str] = Field(None, max_length=200)
    ativo: bool = True


class FornecedorCreate(FornecedorBase):
    pass


class FornecedorUpdate(BaseModel):
    razao_social: Optional[str] = Field(None, max_length=150)
    cnpj: Optional[str] = Field(None, max_length=18)
    contato: Optional[str] = Field(None, max_length=100)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=150)
    endereco: Optional[str] = Field(None, max_length=200)
    ativo: Optional[bool] = None


class FornecedorResponse(FornecedorBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)