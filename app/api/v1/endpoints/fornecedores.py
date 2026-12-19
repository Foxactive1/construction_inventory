# app/api/v1/endpoints/fornecedores.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_almoxarife_or_above
from app.models import Fornecedor
from app.schemas import FornecedorCreate, FornecedorUpdate, FornecedorResponse
from app.services import FornecedorService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError

router = APIRouter()


@router.get("/", response_model=List[FornecedorResponse])
def list_fornecedores(skip: int = 0, limit: int = 100, ativos: bool = True, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    # Filter before offset/limit: filtering the page afterwards made
    # pagination return short pages while more active rows existed,
    # which breaks clients that page until a short page.
    query = db.query(Fornecedor)
    if ativos:
        query = query.filter(Fornecedor.ativo.is_(True))
    return (
        query.order_by(Fornecedor.id.desc())
        .offset(max(skip, 0))
        .limit(min(max(limit, 1), 1000))
        .all()
    )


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
