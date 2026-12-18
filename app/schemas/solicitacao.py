from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.models.solicitacao import StatusSolicitacao

class SolicitacaoMaterialBase(BaseModel):
    obra_id: int
    usuario_id: int
    material_id: int
    quantidade: Decimal = Field(..., gt=0)
    justificativa: Optional[str] = None
    status: StatusSolicitacao = StatusSolicitacao.PENDENTE
    aprovado_por: Optional[int] = None

class SolicitacaoMaterialCreate(SolicitacaoMaterialBase):
    # The API derives the requester from the authenticated JWT, never from client input.
    usuario_id: Optional[int] = None
    status: StatusSolicitacao = StatusSolicitacao.PENDENTE
    aprovado_por: Optional[int] = None

class SolicitacaoMaterialUpdate(BaseModel):
    obra_id: Optional[int] = None
    usuario_id: Optional[int] = None
    material_id: Optional[int] = None
    quantidade: Optional[Decimal] = Field(None, gt=0)
    justificativa: Optional[str] = None
    status: Optional[StatusSolicitacao] = None
    aprovado_por: Optional[int] = None

class SolicitacaoMaterialResponse(SolicitacaoMaterialBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)
