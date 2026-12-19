from typing import Optional

from pydantic import ConfigDict, Field

from app.schemas.base import IdPositivo, InputModel, ResponseModel


class ObraUsuarioCreate(InputModel):
    usuario_id: IdPositivo
    papel: Optional[str] = Field(None, min_length=1, max_length=50)


class ObraUsuarioResponse(ResponseModel):
    id: int
    obra_id: int
    usuario_id: int
    papel: Optional[str] = None
    usuario_nome: str
    # Masked (empty) for readers below operador level; see obras endpoint.
    usuario_email: str

    model_config = ConfigDict(from_attributes=True)
