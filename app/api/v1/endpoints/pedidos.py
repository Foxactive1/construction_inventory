# app/api/v1/endpoints/pedidos.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_gerente_or_above, require_almoxarife_or_above
from app.schemas import PedidoCompraCreate, PedidoCompraUpdate, PedidoCompraResponse, StatusAlteracaoRequest, RecebimentoRequest
from app.services import PedidoCompraService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError
from app.models.pedido_compra import StatusPedidoCompra

router = APIRouter()


@router.get("/", response_model=List[PedidoCompraResponse])
def list_pedidos(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    return PedidoCompraService(db).get_all(skip=skip, limit=limit)


@router.get("/{pedido_id}", response_model=PedidoCompraResponse)
def get_pedido(pedido_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    try:
        return PedidoCompraService(db).get(pedido_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/", response_model=PedidoCompraResponse, status_code=status.HTTP_201_CREATED)
def create_pedido(data: PedidoCompraCreate, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    try:
        payload = data.model_copy(update={"usuario_id": current_user.id, "status": StatusPedidoCompra.RASCUNHO})
        return PedidoCompraService(db).create(payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{pedido_id}", response_model=PedidoCompraResponse)
def update_pedido(pedido_id: int, data: PedidoCompraUpdate, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    try:
        return PedidoCompraService(db).update(pedido_id, data)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValidationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{pedido_id}/status", response_model=PedidoCompraResponse)
def alterar_status_pedido(pedido_id: int, body: StatusAlteracaoRequest, db: Session = Depends(get_db), current_user=Depends(require_gerente_or_above)):
    try:
        return PedidoCompraService(db).alterar_status(pedido_id, StatusPedidoCompra(body.novo_status), current_user.id)
    except (NotFoundError, InvalidStatusTransitionError, ValidationError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/itens/{item_id}/receber", response_model=PedidoCompraResponse)
def receber_item_pedido(item_id: int, body: RecebimentoRequest, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    service = PedidoCompraService(db)
    try:
        item = service.receber_item(item_id, body.quantidade, current_user.id)
        return service.get(item.pedido_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValidationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
