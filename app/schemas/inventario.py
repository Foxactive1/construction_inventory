from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import ConfigDict, Field, model_validator

from app.models.inventario import StatusContagem
from app.schemas.base import (
    Decimal12,
    Decimal12NaoNegativo,
    IdPositivo,
    InputModel,
    ResponseModel,
    UpdateModel,
)


class ItemContagemInventarioCreate(InputModel):
    material_id: IdPositivo
    quantidade_contada: Decimal12NaoNegativo
    # Server-computed snapshot fields, accepted and ignored for client
    # compatibility (the service recomputes from the current balance).
    quantidade_sistema: Decimal12NaoNegativo = Decimal(0)
    diferenca: Decimal12 = Decimal(0)


class ItemContagemInventarioUpdate(UpdateModel):
    quantidade_contada: Optional[Decimal12NaoNegativo] = None


class ItemContagemInventarioResponse(ResponseModel):
    id: int
    material_id: int
    quantidade_sistema: Decimal12NaoNegativo
    quantidade_contada: Decimal12NaoNegativo
    diferenca: Decimal12
    model_config = ConfigDict(from_attributes=True)


class ContagemInventarioCreate(InputModel):
    obra_id: IdPositivo
    observacao: Optional[str] = None
    itens: List[ItemContagemInventarioCreate] = Field(..., min_length=1, max_length=500)
    # Server-derived, accepted only in the initial state.
    usuario_id: Optional[int] = None
    status: StatusContagem = StatusContagem.ABERTA

    @model_validator(mode="after")
    def _estado_inicial(self):
        if self.status is not StatusContagem.ABERTA:
            raise ValueError("Nova contagem nasce aberta; use finalizar/aprovar/cancelar.")
        return self


class ContagemInventarioUpdate(UpdateModel):
    """Only observacao is editable, and only while aberta/em_andamento
    (service-enforced); status/data_fim/obra/usuario are flow-owned."""

    nullable_fields = frozenset({"observacao"})

    observacao: Optional[str] = None


class ContagemInventarioResponse(ResponseModel):
    id: int
    obra_id: int
    usuario_id: int
    status: StatusContagem
    observacao: Optional[str] = None
    data_inicio: datetime
    data_fim: Optional[datetime] = None
    itens: List[ItemContagemInventarioResponse] = []
    model_config = ConfigDict(from_attributes=True)


# Backwards-compatible aliases.
ItemContagemInventarioBase = ItemContagemInventarioCreate
ContagemInventarioBase = ContagemInventarioCreate
