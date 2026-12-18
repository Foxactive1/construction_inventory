from decimal import Decimal
from typing import Optional, Dict, List
from pydantic import BaseModel, Field, ConfigDict

class PerfilBase(BaseModel):
    nome: str = Field(..., max_length=50)
    descricao: Optional[str] = Field(None, max_length=200)
    permissoes: Dict = Field(default_factory=dict)

class PerfilCreate(PerfilBase):
    pass

class PerfilUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=50)
    descricao: Optional[str] = Field(None, max_length=200)
    permissoes: Optional[Dict] = None

class PerfilResponse(PerfilBase):
    id: int
    model_config = ConfigDict(from_attributes=True)