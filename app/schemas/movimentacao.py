from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import ConfigDict, Field, model_validator

from app.models.estoque import TipoMovimentacao
from app.schemas.base import (
    Decimal12NaoNegativo,
    Decimal12Positivo,
    IdPositivo,
    InputModel,
    ResponseModel,
    UpdateModel,
)


class TipoMovimentacaoInput(str, Enum):
    """Tipos aceitos pela API (pacote 3, item 17).

    ``transferencia_entrada`` and ``ajuste_inventario`` are system legs
    (transfer destination / inventory approval), never direct input:
    a transfer is requested once as ``transferencia_saida`` with
    ``obra_destino_id`` and both legs are written atomically.
    """

    ENTRADA = "entrada"
    SAIDA = "saida"
    TRANSFERENCIA_SAIDA = "transferencia_saida"


class MovimentacaoEstoqueCreate(InputModel):
    obra_id: IdPositivo
    material_id: IdPositivo
    tipo: TipoMovimentacaoInput
    quantidade: Decimal12Positivo
    # Entrada manual exige valor_unitario > 0 (regra no serviço, para
    # não diluir o custo médio); quando informado, sempre > 0.
    valor_unitario: Optional[Decimal12Positivo] = None
    obra_destino_id: Optional[IdPositivo] = None
    documento: Optional[str] = Field(None, max_length=100)
    observacao: Optional[str] = None

    @model_validator(mode="after")
    def _destino_so_na_transferencia(self):
        if self.tipo is TipoMovimentacaoInput.TRANSFERENCIA_SAIDA:
            if self.obra_destino_id is None:
                raise ValueError("Transferência exige obra_destino_id.")
            if self.obra_destino_id == self.obra_id:
                raise ValueError("Obra de destino deve ser diferente da obra de origem.")
        elif self.obra_destino_id is not None:
            raise ValueError("obra_destino_id só é aceito em transferência.")
        return self


# Backwards-compatible alias: the create schema is the input contract.
MovimentacaoEstoqueBase = MovimentacaoEstoqueCreate


class MovimentacaoEstoqueUpdate(UpdateModel):
    """Ledger rows are immutable; kept only as a strict contract."""

    nullable_fields = frozenset({"documento", "observacao"})

    tipo: Optional[TipoMovimentacaoInput] = None
    quantidade: Optional[Decimal12Positivo] = None
    valor_unitario: Optional[Decimal12Positivo] = None
    documento: Optional[str] = Field(None, max_length=100)
    observacao: Optional[str] = None


class MovimentacaoEstoqueResponse(ResponseModel):
    # obra_id/material_id are derived from the related estoque (see model
    # properties); estoque_id/usuario_id expose the ledger row itself.
    id: int
    estoque_id: int
    usuario_id: int
    obra_id: int
    material_id: int
    tipo: TipoMovimentacao
    quantidade: Decimal12Positivo
    valor_unitario: Optional[Decimal12NaoNegativo] = None
    obra_destino_id: Optional[int] = None
    documento: Optional[str] = None
    observacao: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
