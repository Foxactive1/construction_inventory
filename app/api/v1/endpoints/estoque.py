# app/api/v1/endpoints/estoque.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from decimal import Decimal

from app.api.deps import get_db, get_current_active_user, require_almoxarife_or_above
from app.schemas import EstoqueCreate, EstoqueUpdate, EstoqueResponse
from app.services import EstoqueService
from app.services.exceptions import NotFoundError, DuplicateError

router = APIRouter()

@router.get("/", response_model=List[EstoqueResponse])
def list_estoques(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = EstoqueService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{estoque_id}", response_model=EstoqueResponse)
def get_estoque(
    estoque_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = EstoqueService(db)
    try:
        return service.get(estoque_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/por-obra-material/", response_model=EstoqueResponse)
def get_estoque_by_obra_material(
    obra_id: int,
    material_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = EstoqueService(db)
    try:
        return service.get_by_obra_material(obra_id, material_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=EstoqueResponse, status_code=status.HTTP_201_CREATED)
def create_estoque(
    data: EstoqueCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = EstoqueService(db)
    try:
        return service.create(data)
    except (NotFoundError, DuplicateError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{estoque_id}", response_model=EstoqueResponse)
def update_estoque(
    estoque_id: int,
    data: EstoqueUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = EstoqueService(db)
    try:
        return service.update(estoque_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{estoque_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_estoque(
    estoque_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    service = EstoqueService(db)
    try:
        service.delete(estoque_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))