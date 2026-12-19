# app/api/v1/endpoints/usuarios.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.schemas import UsuarioCreate, UsuarioUpdate, UsuarioResponse
from app.services import UsuarioService
from app.services.exceptions import NotFoundError, DuplicateError, ValidationError

router = APIRouter()

@router.get("/", response_model=List[UsuarioResponse])
def list_usuarios(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = UsuarioService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{usuario_id}", response_model=UsuarioResponse)
def get_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = UsuarioService(db)
    try:
        return service.get(usuario_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def create_usuario(
    data: UsuarioCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = UsuarioService(db)
    try:
        return service.create(data)
    except (DuplicateError, NotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{usuario_id}", response_model=UsuarioResponse)
def update_usuario(
    usuario_id: int,
    data: UsuarioUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = UsuarioService(db)
    try:
        return service.update(usuario_id, data, ator=current_user)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = UsuarioService(db)
    try:
        service.delete(usuario_id, ator=current_user)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=str(e))