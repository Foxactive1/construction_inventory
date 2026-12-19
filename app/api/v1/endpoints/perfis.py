# app/api/v1/endpoints/perfis.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.schemas import PerfilCreate, PerfilUpdate, PerfilResponse
from app.services import PerfilService
from app.services.exceptions import NotFoundError, DuplicateError, ValidationError

router = APIRouter()

@router.get("/", response_model=List[PerfilResponse])
def list_perfis(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = PerfilService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{perfil_id}", response_model=PerfilResponse)
def get_perfil(
    perfil_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = PerfilService(db)
    try:
        return service.get(perfil_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=PerfilResponse, status_code=status.HTTP_201_CREATED)
def create_perfil(
    data: PerfilCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = PerfilService(db)
    try:
        return service.create(data)
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.put("/{perfil_id}", response_model=PerfilResponse)
def update_perfil(
    perfil_id: int,
    data: PerfilUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = PerfilService(db)
    try:
        return service.update(perfil_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{perfil_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_perfil(
    perfil_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    # Real delete when unused; explicit 409 when protected/in use.
    service = PerfilService(db)
    try:
        service.delete(perfil_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except (ValidationError, DuplicateError) as e:
        raise HTTPException(status_code=409, detail=str(e))