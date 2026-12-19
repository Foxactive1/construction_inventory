# app/schemas/auditoria.py
from datetime import datetime
from typing import Dict, Optional

from pydantic import ConfigDict, Field

from app.schemas.base import IdPositivo, InputModel, ResponseModel, UpdateModel


class AuditoriaBase(InputModel):
    usuario_id: Optional[IdPositivo] = None
    acao: str = Field(..., min_length=1, max_length=100)
    entidade: str = Field(..., min_length=1, max_length=100)
    entidade_id: Optional[str] = Field(None, max_length=50)
    dados_antes: Optional[Dict] = None
    dados_depois: Optional[Dict] = None
    ip: Optional[str] = Field(None, max_length=45)


class AuditoriaCreate(AuditoriaBase):
    pass


class AuditoriaUpdate(UpdateModel):
    nullable_fields = frozenset(
        {"usuario_id", "entidade_id", "dados_antes", "dados_depois", "ip"}
    )

    usuario_id: Optional[IdPositivo] = None
    acao: Optional[str] = Field(None, min_length=1, max_length=100)
    entidade: Optional[str] = Field(None, min_length=1, max_length=100)
    entidade_id: Optional[str] = Field(None, max_length=50)
    dados_antes: Optional[Dict] = None
    dados_depois: Optional[Dict] = None
    ip: Optional[str] = Field(None, max_length=45)


class AuditoriaResponse(ResponseModel):
    id: int
    usuario_id: Optional[int] = None
    acao: str
    entidade: str
    entidade_id: Optional[str] = None
    dados_antes: Optional[Dict] = None
    dados_depois: Optional[Dict] = None
    ip: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
