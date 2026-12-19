# app/schemas/material.py
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.base import (
    Decimal10NaoNegativo,
    Decimal12NaoNegativo,
    IdPositivo,
    InputModel,
    UpdateModel,
)


def _empty_to_none(value):
    if isinstance(value, str) and not value.strip():
        return None
    return value.strip().lower() if isinstance(value, str) else value


# Categoria
class CategoriaMaterialBase(InputModel):
    nome: str = Field(..., min_length=1, max_length=80)
    descricao: Optional[str] = Field(None, max_length=200)
    ativo: bool = True


class CategoriaMaterialCreate(CategoriaMaterialBase):
    pass


class CategoriaMaterialUpdate(UpdateModel):
    nullable_fields = frozenset({"descricao"})

    nome: Optional[str] = Field(None, min_length=1, max_length=80)
    descricao: Optional[str] = Field(None, max_length=200)
    ativo: Optional[bool] = None


class CategoriaMaterialResponse(CategoriaMaterialBase):
    id: int
    model_config = ConfigDict(from_attributes=True, extra="ignore")


# Unidade
class UnidadeMedidaBase(InputModel):
    sigla: str = Field(..., min_length=1, max_length=10)
    descricao: Optional[str] = Field(None, max_length=100)
    ativo: bool = True


class UnidadeMedidaCreate(UnidadeMedidaBase):
    pass


class UnidadeMedidaUpdate(UpdateModel):
    nullable_fields = frozenset({"descricao"})

    sigla: Optional[str] = Field(None, min_length=1, max_length=10)
    descricao: Optional[str] = Field(None, max_length=100)
    ativo: Optional[bool] = None


class UnidadeMedidaResponse(UnidadeMedidaBase):
    id: int
    model_config = ConfigDict(from_attributes=True, extra="ignore")


# Material
class MaterialBase(InputModel):
    codigo: str = Field(..., min_length=1, max_length=30)
    nome: str = Field(..., min_length=1, max_length=100)
    descricao: Optional[str] = None
    categoria_id: IdPositivo
    unidade_id: IdPositivo
    estoque_minimo: Decimal10NaoNegativo = Decimal(0)
    # estoque_maximo = 0 means "no ceiling"; when > 0 it must be >= minimo.
    estoque_maximo: Decimal10NaoNegativo = Decimal(0)
    # Read-only/derived (weighted average of the estoques). Accepted in
    # input for frontend compatibility but never applied by the service.
    custo_medio: Decimal12NaoNegativo = Decimal(0)
    ativo: bool = True

    @model_validator(mode="after")
    def _minimo_nao_excede_maximo(self):
        if self.estoque_maximo > 0 and self.estoque_minimo > self.estoque_maximo:
            raise ValueError("estoque_minimo não pode ser maior que estoque_maximo.")
        return self


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(UpdateModel):
    nullable_fields = frozenset({"descricao"})

    codigo: Optional[str] = Field(None, min_length=1, max_length=30)
    nome: Optional[str] = Field(None, min_length=1, max_length=100)
    descricao: Optional[str] = None
    categoria_id: Optional[IdPositivo] = None
    unidade_id: Optional[IdPositivo] = None
    estoque_minimo: Optional[Decimal10NaoNegativo] = None
    estoque_maximo: Optional[Decimal10NaoNegativo] = None
    custo_medio: Optional[Decimal12NaoNegativo] = None
    ativo: Optional[bool] = None

    @model_validator(mode="after")
    def _minimo_nao_excede_maximo(self):
        if (
            self.estoque_minimo is not None
            and self.estoque_maximo is not None
            and self.estoque_maximo > 0
            and self.estoque_minimo > self.estoque_maximo
        ):
            raise ValueError("estoque_minimo não pode ser maior que estoque_maximo.")
        return self


class MaterialResponse(MaterialBase):
    id: int
    created_at: datetime
    updated_at: datetime
    # Masked to null for readers below operador level (custos sensíveis).
    custo_medio: Optional[Decimal12NaoNegativo] = None
    @model_validator(mode="after")
    def _minimo_nao_excede_maximo(self):  # responses never re-validate legacy rows
        return self

    categoria: Optional[CategoriaMaterialResponse] = None
    unidade: Optional[UnidadeMedidaResponse] = None
    model_config = ConfigDict(from_attributes=True, extra="ignore")


# Fornecedor
class FornecedorBase(InputModel):
    razao_social: str = Field(..., min_length=1, max_length=150)
    cnpj: str = Field(..., min_length=14, max_length=18)
    contato: Optional[str] = Field(None, max_length=100)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = Field(None, max_length=150)
    endereco: Optional[str] = Field(None, max_length=200)
    ativo: bool = True

    _email_normalizado = field_validator("email", mode="before")(_empty_to_none)


class FornecedorCreate(FornecedorBase):
    pass


class FornecedorUpdate(UpdateModel):
    nullable_fields = frozenset({"contato", "telefone", "email", "endereco"})

    razao_social: Optional[str] = Field(None, min_length=1, max_length=150)
    cnpj: Optional[str] = Field(None, min_length=14, max_length=18)
    contato: Optional[str] = Field(None, max_length=100)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = Field(None, max_length=150)
    endereco: Optional[str] = Field(None, max_length=200)
    ativo: Optional[bool] = None

    _email_normalizado = field_validator("email", mode="before")(_empty_to_none)


class FornecedorResponse(FornecedorBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, extra="ignore")
