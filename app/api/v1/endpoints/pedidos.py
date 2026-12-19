# app/api/v1/endpoints/pedidos.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from sqlalchemy import and_, or_
from sqlalchemy.orm import selectinload

from app.api.deps import (
    clamp_pagination,
    get_db,
    get_current_active_user,
    is_admin,
    obra_ids_with_min_level,
    require_gerente_or_above,
    require_almoxarife_or_above,
    require_obra_access,
    require_obra_level,
)
from app.core.roles import OPERADOR_LEVEL, role_level
from app.models.pedido_compra import ItemPedidoCompra, PedidoCompra
from app.schemas import PedidoCompraCreate, PedidoCompraUpdate, PedidoCompraResponse, StatusAlteracaoRequest, RecebimentoRequest
from app.services import PedidoCompraService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError
from app.models.pedido_compra import StatusPedidoCompra

router = APIRouter()


def _require_pedido_access(db, current_user, pedido) -> None:
    """Obra-bound orders follow current obra membership (item 9): the
    creator keeps no perpetual access after leaving the obra. Central
    orders (no obra) stay with their creator; admins see everything.
    Obra orders also require operador+ effective level (valores)."""
    if is_admin(current_user):
        return
    if pedido.obra_id is None:
        if pedido.usuario_id == current_user.id:
            return
        raise HTTPException(status_code=403, detail="Você não tem acesso a este pedido.")
    allowed = obra_ids_with_min_level(db, current_user, OPERADOR_LEVEL) or set()
    if pedido.obra_id not in allowed:
        raise HTTPException(status_code=403, detail="Você não tem acesso a este pedido.")


@router.get("/", response_model=List[PedidoCompraResponse])
def list_pedidos(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    skip, limit = clamp_pagination(skip, limit)
    query = db.query(PedidoCompra).options(selectinload(PedidoCompra.itens))
    if is_admin(current_user):
        return query.order_by(PedidoCompra.id.desc()).offset(skip).limit(limit).all()
    allowed = obra_ids_with_min_level(db, current_user, OPERADOR_LEVEL) or set()
    return (
        query.filter(or_(
            PedidoCompra.obra_id.in_(allowed),
            and_(PedidoCompra.obra_id.is_(None), PedidoCompra.usuario_id == current_user.id),
        ))
        .order_by(PedidoCompra.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{pedido_id}", response_model=PedidoCompraResponse)
def get_pedido(pedido_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    try:
        pedido = PedidoCompraService(db).get(pedido_id)
        _require_pedido_access(db, current_user, pedido)
        return pedido
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/", response_model=PedidoCompraResponse, status_code=status.HTTP_201_CREATED)
def create_pedido(data: PedidoCompraCreate, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    if data.obra_id is not None:
        require_obra_access(db, current_user, data.obra_id)
        require_obra_level(db, current_user, data.obra_id, OPERADOR_LEVEL)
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
        _require_pedido_access(db, current_user, PedidoCompraService(db).get(pedido_id))
        if data.obra_id is not None:
            require_obra_access(db, current_user, data.obra_id)
            require_obra_level(db, current_user, data.obra_id, OPERADOR_LEVEL)
        return PedidoCompraService(db).update(pedido_id, data)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValidationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{pedido_id}/status", response_model=PedidoCompraResponse)
def alterar_status_pedido(pedido_id: int, body: StatusAlteracaoRequest, db: Session = Depends(get_db), current_user=Depends(require_gerente_or_above)):
    try:
        _require_pedido_access(db, current_user, PedidoCompraService(db).get(pedido_id))
        return PedidoCompraService(db).alterar_status(pedido_id, StatusPedidoCompra(body.novo_status), current_user.id)
    except (NotFoundError, InvalidStatusTransitionError, ValidationError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/itens/{item_id}/receber", response_model=PedidoCompraResponse)
def receber_item_pedido(item_id: int, body: RecebimentoRequest, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    service = PedidoCompraService(db)
    try:
        item_ref = db.query(ItemPedidoCompra).filter(ItemPedidoCompra.id == item_id).first()
        if item_ref is not None:
            _require_pedido_access(db, current_user, service.get(item_ref.pedido_id))
        item = service.receber_item(item_id, body.quantidade, current_user.id)
        return service.get(item.pedido_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValidationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
