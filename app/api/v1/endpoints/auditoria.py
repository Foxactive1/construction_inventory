# app/api/v1/endpoints/auditoria.py
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.schemas import AuditoriaResponse
from app.services import AuditoriaService
from app.services.exceptions import NotFoundError

router = APIRouter()

@router.get("/", response_model=List[AuditoriaResponse])
def list_auditorias(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = AuditoriaService(db)
    return service.get_all(skip=max(skip, 0), limit=min(max(limit, 1), 1000))

# NOTE: /entidade/{entidade} must be declared before /{auditoria_id};
# otherwise "entidade" is captured as the id and the route answers 422
# (unreachable-route finding of the 2026-12-19 audit).
@router.get("/entidade/{entidade}", response_model=List[AuditoriaResponse])
def list_auditorias_by_entidade(
    entidade: str,
    entidade_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = AuditoriaService(db)
    return service.list_by_entidade(entidade, entidade_id, skip, limit)

@router.get("/{auditoria_id}", response_model=AuditoriaResponse)
def get_auditoria(
    auditoria_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = AuditoriaService(db)
    try:
        return service.get(auditoria_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

# POST removido – criação apenas via serviço interno
