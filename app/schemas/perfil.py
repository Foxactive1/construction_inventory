from typing import Dict, Optional

from pydantic import ConfigDict, Field

from app.schemas.base import InputModel, UpdateModel


class PerfilBase(InputModel):
    nome: str = Field(..., min_length=1, max_length=50)
    descricao: Optional[str] = Field(None, max_length=200)
    permissoes: Dict = Field(default_factory=dict)


class PerfilCreate(PerfilBase):
    pass


class PerfilUpdate(UpdateModel):
    nullable_fields = frozenset({"descricao"})

    nome: Optional[str] = Field(None, min_length=1, max_length=50)
    descricao: Optional[str] = Field(None, max_length=200)
    permissoes: Optional[Dict] = None


class PerfilResponse(PerfilBase):
    id: int
    model_config = ConfigDict(from_attributes=True, extra="ignore")
