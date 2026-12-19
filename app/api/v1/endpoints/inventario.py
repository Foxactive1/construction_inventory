# app/api/v1/endpoints/inventario.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from sqlalchemy.orm import selectinload

from app.api.deps import (
    clamp_pagination,
    get_db,
    is_admin,
    obra_ids_with_min_level,
    require_almoxarife_or_above,
    require_gerente_or_above,
    require_obra_access,
    require_obra_level,
)
from app.core.roles import GERENTE_LEVEL, OPERADOR_LEVEL
from app.models.inventario import ContagemInventario
from app.schemas import ContagemInventarioCreate, ContagemInventarioUpdate, ContagemInventarioResponse
from app.services import ContagemInventarioService
from app.models.inventario import StatusContagem
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError

router = APIRouter()

@router.get("/", response_model=List[ContagemInventarioResponse])
def list_contagens(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    skip, limit = clamp_pagination(skip, limit)
    query = db.query(ContagemInventario).options(selectinload(ContagemInventario.itens))
    if is_admin(current_user):
        return query.order_by(ContagemInventario.id.desc()).offset(skip).limit(limit).all()
    allowed = obra_ids_with_min_level(db, current_user, OPERADOR_LEVEL) or set()
    return (
        query.filter(ContagemInventario.obra_id.in_(allowed))
        .order_by(ContagemInventario.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

@router.get("/{contagem_id}", response_model=ContagemInventarioResponse)
def get_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = ContagemInventarioService(db)
    try:
        contagem = service.get(contagem_id)
        require_obra_access(db, current_user, contagem.obra_id)
        require_obra_level(db, current_user, contagem.obra_id, OPERADOR_LEVEL)
        return contagem
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=ContagemInventarioResponse, status_code=status.HTTP_201_CREATED)
def create_contagem(
    data: ContagemInventarioCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    require_obra_access(db, current_user, data.obra_id)
    require_obra_level(db, current_user, data.obra_id, OPERADOR_LEVEL)
    service = ContagemInventarioService(db)
    try:
        payload = data.model_copy(update={"usuario_id": current_user.id, "status": StatusContagem.ABERTA})
        return service.create(payload)
    except NotFoundError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{contagem_id}", response_model=ContagemInventarioResponse)
def update_contagem(
    contagem_id: int,
    data: ContagemInventarioUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = ContagemInventarioService(db)
    try:
        contagem = service.get(contagem_id)
        require_obra_access(db, current_user, contagem.obra_id)
        require_obra_level(db, current_user, contagem.obra_id, OPERADOR_LEVEL)
        return service.update(contagem_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidStatusTransitionError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{contagem_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    # DELETE = cancelar while aberta/em_andamento; terminal counts are
    # history and answer an explicit 409 with their status.
    service = ContagemInventarioService(db)
    try:
        contagem = service.get(contagem_id)
        require_obra_access(db, current_user, contagem.obra_id)
        require_obra_level(db, current_user, contagem.obra_id, OPERADOR_LEVEL)
        service.cancelar(contagem_id, current_user.id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidStatusTransitionError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.post("/{contagem_id}/finalizar", response_model=ContagemInventarioResponse)
def finalizar_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ContagemInventarioService(db)
    try:
        obra_id = service.get(contagem_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, GERENTE_LEVEL)
        return service.finalizar(contagem_id)
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{contagem_id}/aprovar", response_model=ContagemInventarioResponse)
def aprovar_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ContagemInventarioService(db)
    try:
        obra_id = service.get(contagem_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, GERENTE_LEVEL)
        return service.aprovar(contagem_id, current_user.id)
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{contagem_id}/cancelar", response_model=ContagemInventarioResponse)
def cancelar_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ContagemInventarioService(db)
    try:
        obra_id = service.get(contagem_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, GERENTE_LEVEL)
        return service.cancelar(contagem_id, current_user.id)
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))