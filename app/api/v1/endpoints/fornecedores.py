# app/api/v1/endpoints/fornecedores.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_almoxarife_or_above
from app.schemas import FornecedorCreate, FornecedorUpdate, FornecedorResponse
from app.services import FornecedorService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError

router = APIRouter()


@router.get("/", response_model=List[FornecedorResponse])
def list_fornecedores(skip: int = 0, limit: int = 100, ativos: bool = True, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    results = FornecedorService(db).get_all(skip=skip, limit=limit)
    return [item for item in results if item.ativo] if ativos else results


@router.get("/{fornecedor_id}", response_model=FornecedorResponse)
def get_fornecedor(fornecedor_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    try:
        return FornecedorService(db).get(fornecedor_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/", response_model=FornecedorResponse, status_code=status.HTTP_201_CREATED)
def create_fornecedor(data: FornecedorCreate, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    try:
        return FornecedorService(db).create(data)
    except DuplicateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.put("/{fornecedor_id}", response_model=FornecedorResponse)
def update_fornecedor(fornecedor_id: int, data: FornecedorUpdate, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    try:
        return FornecedorService(db).update(fornecedor_id, data)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/{fornecedor_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_fornecedor(fornecedor_id: int, db: Session = Depends(get_db), current_user=Depends(require_almoxarife_or_above)):
    try:
        FornecedorService(db).update(fornecedor_id, FornecedorUpdate(ativo=False))
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
