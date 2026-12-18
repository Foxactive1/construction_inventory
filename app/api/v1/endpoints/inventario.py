# app/api/v1/endpoints/inventario.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_almoxarife_or_above, require_gerente_or_above
from app.schemas import ContagemInventarioCreate, ContagemInventarioUpdate, ContagemInventarioResponse
from app.services import ContagemInventarioService
from app.models.inventario import StatusContagem
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError

router = APIRouter()

@router.get("/", response_model=List[ContagemInventarioResponse])
def list_contagens(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = ContagemInventarioService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{contagem_id}", response_model=ContagemInventarioResponse)
def get_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = ContagemInventarioService(db)
    try:
        return service.get(contagem_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=ContagemInventarioResponse, status_code=status.HTTP_201_CREATED)
def create_contagem(
    data: ContagemInventarioCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = ContagemInventarioService(db)
    try:
        payload = data.model_copy(update={"usuario_id": current_user.id, "status": StatusContagem.ABERTA})
        return service.create(payload)
    except NotFoundError as e:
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
        payload = data.model_copy(update={"usuario_id": contagem.usuario_id, "obra_id": contagem.obra_id, "status": contagem.status})
        return service.update(contagem_id, payload)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{contagem_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = ContagemInventarioService(db)
    raise HTTPException(status_code=409, detail="Este registro deve ser encerrado ou inativado pelo fluxo operacional para preservar o histórico.")

@router.post("/{contagem_id}/finalizar", response_model=ContagemInventarioResponse)
def finalizar_contagem(
    contagem_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ContagemInventarioService(db)
    try:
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
        return service.cancelar(contagem_id, current_user.id)
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))