from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.models.obra import StatusObra

class ObraBase(BaseModel):
    codigo: str = Field(..., max_length=30)
    nome: str = Field(..., max_length=100)
    descricao: Optional[str] = Field(None)
    endereco: Optional[str] = Field(None, max_length=200)
    responsavel_id: Optional[int] = None
    status: StatusObra = StatusObra.ATIVA

class ObraCreate(ObraBase):
    pass

class ObraUpdate(BaseModel):
    codigo: Optional[str] = Field(None, max_length=30)
    nome: Optional[str] = Field(None, max_length=100)
    descricao: Optional[str] = None
    endereco: Optional[str] = Field(None, max_length=200)
    responsavel_id: Optional[int] = None
    status: Optional[StatusObra] = None

class ObraResponse(ObraBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)