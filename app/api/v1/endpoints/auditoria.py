# app/api/v1/endpoints/auditoria.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user
from app.schemas import AuditoriaCreate, AuditoriaUpdate, AuditoriaResponse
from app.services import AuditoriaService
from app.services.exceptions import NotFoundError

router = APIRouter()

@router.get("/", response_model=List[AuditoriaResponse])
def list_auditorias(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = AuditoriaService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{auditoria_id}", response_model=AuditoriaResponse)
def get_auditoria(
    auditoria_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = AuditoriaService(db)
    try:
        return service.get(auditoria_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/entidade/{entidade}", response_model=List[AuditoriaResponse])
def list_auditorias_by_entidade(
    entidade: str,
    entidade_id: str = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = AuditoriaService(db)
    return service.list_by_entidade(entidade, entidade_id, skip, limit)

# POST removido – criação apenas via serviço interno