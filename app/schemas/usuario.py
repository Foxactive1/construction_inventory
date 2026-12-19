from datetime import datetime
from typing import Optional

from pydantic import ConfigDict, EmailStr, Field, field_validator

from app.schemas.base import IdPositivo, InputModel, Senha, UpdateModel


def _normalize_email(value):
    return value.strip().lower() if isinstance(value, str) else value


class UsuarioBase(InputModel):
    nome: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=150)
    perfil_id: IdPositivo
    ativo: bool = True

    _email_lower = field_validator("email", mode="before")(_normalize_email)


class UsuarioCreate(UsuarioBase):
    senha: Senha  # será hasheada no serviço


class UsuarioUpdate(UpdateModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=150)
    perfil_id: Optional[IdPositivo] = None
    ativo: Optional[bool] = None
    senha: Optional[Senha] = None

    _email_lower = field_validator("email", mode="before")(_normalize_email)


class UsuarioResponse(UsuarioBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, extra="ignore")
