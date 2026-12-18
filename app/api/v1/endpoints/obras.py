# app/api/v1/endpoints/obras.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_gerente_or_above
from app.schemas import ObraCreate, ObraUpdate, ObraResponse
from app.services import ObraService
from app.services.exceptions import NotFoundError, DuplicateError

router = APIRouter()

@router.get("/", response_model=List[ObraResponse])
def list_obras(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = ObraService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{obra_id}", response_model=ObraResponse)
def get_obra(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = ObraService(db)
    try:
        return service.get(obra_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=ObraResponse, status_code=status.HTTP_201_CREATED)
def create_obra(
    data: ObraCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ObraService(db)
    try:
        return service.create(data)
    except (NotFoundError, DuplicateError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{obra_id}", response_model=ObraResponse)
def update_obra(
    obra_id: int,
    data: ObraUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ObraService(db)
    try:
        return service.update(obra_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{obra_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_obra(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ObraService(db)
    raise HTTPException(status_code=409, detail="Este registro deve ser encerrado ou inativado pelo fluxo operacional para preservar o histórico.")