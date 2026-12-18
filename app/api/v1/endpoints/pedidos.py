# app/api/v1/endpoints/pedidos.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from decimal import Decimal
import logging

from app.api.deps import get_db, get_current_active_user, require_gerente_or_above, require_almoxarife_or_above, require_admin
from app.schemas import (
    PedidoCompraCreate, 
    PedidoCompraUpdate, 
    PedidoCompraResponse,
    StatusAlteracaoRequest,  # NOVO: Schema para alteração de status
    RecebimentoRequest,      # NOVO: Schema para recebimento
)
from app.services import PedidoCompraService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError
from app.models.pedido_compra import StatusPedidoCompra  # CORREÇÃO: Import no topo

logger = logging.getLogger("pedidos")

router = APIRouter()

@router.get("/", response_model=List[PedidoCompraResponse])
def list_pedidos(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Lista pedidos de compra."""
    service = PedidoCompraService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{pedido_id}", response_model=PedidoCompraResponse)
def get_pedido(
    pedido_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Obtém um pedido por ID."""
    service = PedidoCompraService(db)
    try:
        return service.get(pedido_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=PedidoCompraResponse, status_code=status.HTTP_201_CREATED)
def create_pedido(
    data: PedidoCompraCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Cria um novo pedido de compra. Requer almoxarife ou superior."""
    service = PedidoCompraService(db)
    try:
        pedido = service.create(data)
        logger.info(f"Pedido {pedido.id} criado por {current_user.email}")
        return pedido
    except (NotFoundError, ValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{pedido_id}", response_model=PedidoCompraResponse)
def update_pedido(
    pedido_id: int,
    data: PedidoCompraUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Atualiza um pedido de compra."""
    service = PedidoCompraService(db)
    try:
        pedido = service.update(pedido_id, data)
        logger.info(f"Pedido {pedido_id} atualizado por {current_user.email}")
        return pedido
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{pedido_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pedido(
    pedido_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),  # Apenas admin pode deletar
):
    """Remove um pedido de compra."""
    service = PedidoCompraService(db)
    try:
        service.delete(pedido_id)
        logger.info(f"Pedido {pedido_id} deletado por {current_user.email}")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

# CORREÇÃO: Usa schema no body em vez de query param
@router.patch("/{pedido_id}/status", response_model=PedidoCompraResponse)
def alterar_status_pedido(
    pedido_id: int,
    body: StatusAlteracaoRequest,  # CORREÇÃO: Recebe no body, não query param
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    """
    Altera o status de um pedido.
    CORREÇÃO: Recebe status no body e requer gerente ou superior.
    """
    try:
        status_enum = StatusPedidoCompra(body.novo_status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Status inválido")

    service = PedidoCompraService(db)
    try:
        pedido = service.alterar_status(pedido_id, status_enum)
        logger.info(
            f"Status do pedido {pedido_id} alterado para {body.novo_status} "
            f"por {current_user.email}"
        )
        return pedido
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

# CORREÇÃO: Usa schema no body em vez de query param
@router.post("/itens/{item_id}/receber", response_model=PedidoCompraResponse)
def receber_item_pedido(
    item_id: int,
    body: RecebimentoRequest,  # CORREÇÃO: Recebe no body
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """
    Registra recebimento de item de pedido.
    CORREÇÃO: Recebe quantidade no body e requer almoxarife ou superior.
    """
    service = PedidoCompraService(db)
    try:
        item = service.receber_item(item_id, body.quantidade)
        logger.info(
            f"Item {item_id} recebido (qtd: {body.quantidade}) por {current_user.email}"
        )
        return service.get(item.pedido_id)
    except (NotFoundError, ValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e))
