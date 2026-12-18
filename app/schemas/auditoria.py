# app/schemas/auditoria.py
from datetime import datetime
from typing import Optional, Dict
from pydantic import BaseModel, Field, ConfigDict

class AuditoriaBase(BaseModel):
    usuario_id: Optional[int] = None
    acao: str = Field(..., max_length=100)
    entidade: str = Field(..., max_length=100)
    entidade_id: Optional[str] = Field(None, max_length=50)
    dados_antes: Optional[Dict] = None
    dados_depois: Optional[Dict] = None
    ip: Optional[str] = Field(None, max_length=45)

class AuditoriaCreate(AuditoriaBase):
    pass

class AuditoriaUpdate(BaseModel):
    usuario_id: Optional[int] = None
    acao: Optional[str] = Field(None, max_length=100)
    entidade: Optional[str] = Field(None, max_length=100)
    entidade_id: Optional[str] = Field(None, max_length=50)
    dados_antes: Optional[Dict] = None
    dados_depois: Optional[Dict] = None
    ip: Optional[str] = Field(None, max_length=45)

class AuditoriaResponse(AuditoriaBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)