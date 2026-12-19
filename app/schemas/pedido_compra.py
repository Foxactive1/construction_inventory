from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import ConfigDict, Field, model_validator

from app.models.pedido_compra import StatusPedidoCompra
from app.schemas.base import (
    Decimal12NaoNegativo,
    Decimal12Positivo,
    IdPositivo,
    InputModel,
    ResponseModel,
    UpdateModel,
)


class ItemPedidoCompraCreate(InputModel):
    material_id: IdPositivo
    quantidade: Decimal12Positivo
    # Purchase price must be positive: receiving at 0 would dilute the
    # weighted average cost exactly like a valueless entrada.
    valor_unitario: Decimal12Positivo
    quantidade_recebida: Decimal12NaoNegativo = Decimal(0)

    @model_validator(mode="after")
    def _recebida_nasce_zero(self):
        if self.quantidade_recebida != 0:
            raise ValueError("quantidade_recebida é controlada pelo recebimento e nasce zero.")
        return self


class ItemPedidoCompraUpdate(UpdateModel):
    material_id: Optional[IdPositivo] = None
    quantidade: Optional[Decimal12Positivo] = None
    valor_unitario: Optional[Decimal12Positivo] = None


class ItemPedidoCompraResponse(ResponseModel):
    id: int
    material_id: int
    quantidade: Decimal12Positivo
    valor_unitario: Decimal12NaoNegativo
    quantidade_recebida: Decimal12NaoNegativo
    model_config = ConfigDict(from_attributes=True)


class PedidoCompraCreate(InputModel):
    fornecedor_id: IdPositivo
    obra_id: Optional[IdPositivo] = None
    observacao: Optional[str] = None
    itens: List[ItemPedidoCompraCreate] = Field(..., min_length=1, max_length=200)
    # Server-derived, accepted only in the initial state (see solicitacao).
    usuario_id: Optional[int] = None
    status: StatusPedidoCompra = StatusPedidoCompra.RASCUNHO

    @model_validator(mode="after")
    def _estado_inicial_e_itens_unicos(self):
        if self.status is not StatusPedidoCompra.RASCUNHO:
            raise ValueError("Novo pedido nasce em rascunho; use PATCH /status para enviar.")
        materiais = [item.material_id for item in self.itens]
        if len(set(materiais)) != len(materiais):
            raise ValueError("Material repetido no pedido; some as quantidades em um único item.")
        return self


class PedidoCompraUpdate(UpdateModel):
    """Only rascunho orders are editable (service); status/usuario are
    flow-owned and rejected here by extra=forbid."""

    nullable_fields = frozenset({"observacao"})

    fornecedor_id: Optional[IdPositivo] = None
    obra_id: Optional[IdPositivo] = None
    observacao: Optional[str] = None


class PedidoCompraResponse(ResponseModel):
    id: int
    fornecedor_id: int
    obra_id: Optional[int] = None
    usuario_id: int
    status: StatusPedidoCompra
    observacao: Optional[str] = None
    data_pedido: datetime
    created_at: datetime
    updated_at: datetime
    itens: List[ItemPedidoCompraResponse] = []
    model_config = ConfigDict(from_attributes=True)


class StatusAlteracaoRequest(InputModel):
    """Request para alteração de status do pedido."""

    novo_status: StatusPedidoCompra


class RecebimentoRequest(InputModel):
    """Request para recebimento de item do pedido."""

    quantidade: Decimal12Positivo = Field(..., description="Quantidade recebida")


# Backwards-compatible aliases.
ItemPedidoCompraBase = ItemPedidoCompraCreate
PedidoCompraBase = PedidoCompraCreate
