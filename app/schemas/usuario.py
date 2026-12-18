from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, ConfigDict

class UsuarioBase(BaseModel):
    nome: str = Field(..., max_length=100)
    email: EmailStr = Field(..., max_length=150)
    perfil_id: int
    ativo: bool = True

class UsuarioCreate(UsuarioBase):
    senha: str = Field(..., min_length=6)  # será hasheado no serviço

class UsuarioUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=150)
    perfil_id: Optional[int] = None
    ativo: Optional[bool] = None
    senha: Optional[str] = Field(None, min_length=6)

class UsuarioResponse(UsuarioBase):
    id: int
    created_at: datetime
    updated_at: datetime
    # opcional: incluir perfil aninhado
    # perfil: Optional[PerfilResponse] = None
    model_config = ConfigDict(from_attributes=True)