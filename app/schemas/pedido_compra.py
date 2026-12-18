from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from app.models.pedido_compra import StatusPedidoCompra

# ItemPedidoCompra
class ItemPedidoCompraBase(BaseModel):
    material_id: int
    quantidade: Decimal = Field(..., gt=0)
    valor_unitario: Decimal = Field(..., ge=0)
    quantidade_recebida: Decimal = Field(default=Decimal(0), ge=0)
class ItemPedidoCompraCreate(ItemPedidoCompraBase):
    pass

class ItemPedidoCompraUpdate(BaseModel):
    material_id: Optional[int] = None
    quantidade: Optional[Decimal] = Field(None, gt=0)
    valor_unitario: Optional[Decimal] = Field(None, ge=0)
    quantidade_recebida: Optional[Decimal] = Field(None, ge=0)

class ItemPedidoCompraResponse(ItemPedidoCompraBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

# PedidoCompra
class PedidoCompraBase(BaseModel):
    fornecedor_id: int
    obra_id: Optional[int] = None
    usuario_id: Optional[int] = None
    status: StatusPedidoCompra = StatusPedidoCompra.RASCUNHO
    observacao: Optional[str] = None

class PedidoCompraCreate(PedidoCompraBase):
    itens: List[ItemPedidoCompraCreate] = Field(..., min_length=1)

class PedidoCompraUpdate(BaseModel):
    fornecedor_id: Optional[int] = None
    obra_id: Optional[int] = None
    usuario_id: Optional[int] = None
    status: Optional[StatusPedidoCompra] = None
    observacao: Optional[str] = None

class PedidoCompraResponse(PedidoCompraBase):
    id: int
    data_pedido: datetime
    created_at: datetime
    updated_at: datetime
    itens: List[ItemPedidoCompraResponse] = []
    model_config = ConfigDict(from_attributes=True)
    
    # ===== Schemas auxiliares para endpoints =====

class StatusAlteracaoRequest(BaseModel):
    """Request para alteração de status do pedido."""
    novo_status: StatusPedidoCompra

class RecebimentoRequest(BaseModel):
    """Request para recebimento de item do pedido."""
    quantidade: Decimal = Field(..., gt=0, description="Quantidade recebida")