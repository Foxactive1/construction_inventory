from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.models.estoque import TipoMovimentacao

class MovimentacaoEstoqueBase(BaseModel):
    obra_id: int                     # <-- alterado
    material_id: int                 # <-- alterado
    tipo: TipoMovimentacao
    quantidade: Decimal = Field(..., gt=0)
    valor_unitario: Optional[Decimal] = Field(None, ge=0)
    documento: Optional[str] = Field(None, max_length=100)
    observacao: Optional[str] = None

class MovimentacaoEstoqueCreate(MovimentacaoEstoqueBase):
    pass

class MovimentacaoEstoqueUpdate(BaseModel):
    tipo: Optional[TipoMovimentacao] = None
    quantidade: Optional[Decimal] = Field(None, gt=0)
    valor_unitario: Optional[Decimal] = Field(None, ge=0)
    documento: Optional[str] = Field(None, max_length=100)
    observacao: Optional[str] = None

class MovimentacaoEstoqueResponse(MovimentacaoEstoqueBase):
    # obra_id/material_id are derived from the related estoque (see model
    # properties); estoque_id/usuario_id expose the ledger row itself.
    id: int
    estoque_id: int
    usuario_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)