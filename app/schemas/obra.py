from datetime import datetime
from typing import Optional

from pydantic import ConfigDict, Field

from app.models.obra import StatusObra
from app.schemas.base import IdPositivo, InputModel, UpdateModel


class ObraBase(InputModel):
    codigo: str = Field(..., min_length=1, max_length=30)
    nome: str = Field(..., min_length=1, max_length=100)
    descricao: Optional[str] = None
    endereco: Optional[str] = Field(None, max_length=200)
    responsavel_id: Optional[IdPositivo] = None
    status: StatusObra = StatusObra.ATIVA


class ObraCreate(ObraBase):
    pass


class ObraUpdate(UpdateModel):
    nullable_fields = frozenset({"descricao", "endereco", "responsavel_id"})

    codigo: Optional[str] = Field(None, min_length=1, max_length=30)
    nome: Optional[str] = Field(None, min_length=1, max_length=100)
    descricao: Optional[str] = None
    endereco: Optional[str] = Field(None, max_length=200)
    responsavel_id: Optional[IdPositivo] = None
    status: Optional[StatusObra] = None


class ObraResponse(ObraBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, extra="ignore")
