from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class ObraUsuarioCreate(BaseModel):
    usuario_id: int = Field(..., gt=0)
    papel: Optional[str] = Field(None, max_length=50)


class ObraUsuarioResponse(BaseModel):
    id: int
    obra_id: int
    usuario_id: int
    papel: Optional[str] = None
    usuario_nome: str
    usuario_email: str

    model_config = ConfigDict(from_attributes=True)
