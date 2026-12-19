# app/api/v1/endpoints/fornecedores.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import clamp_pagination, get_db, require_almoxarife_or_above, require_usuario_or_above
from app.core.roles import OPERADOR_LEVEL, role_level
from app.models import Fornecedor
from app.schemas import FornecedorCreate, FornecedorUpdate, FornecedorResponse
from app.services import FornecedorService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError

router = APIRouter()


def _mascarar(rows, current_user):
    """Contato/telefone/email only for operador+ (item 4)."""
    if role_level(current_user) >= OPERADOR_LEVEL:
        return rows
    mascarados = []
    for row in rows:
        dados = FornecedorResponse.model_validate(row).model_dump()
        dados["contato"] = dados["telefone"] = dados["email"] = None
        mascarados.append(dados)
    return mascarados


@router.get("/", response_model=List[FornecedorResponse])
def list_fornecedores(skip: int = 0, limit: int = 100, ativos: bool = True, db: Session = Depends(get_db), current_user=Depends(require_usuario_or_above)):
    # Filter before offset/limit: filtering the page afterwards made
    # pagination return short pages while more active rows existed,
    # which breaks clients that page until a short page.
    query = db.query(Fornecedor)
    if ativos:
        query = query.filter(Fornecedor.ativo.is_(True))
    skip, limit = clamp_pagination(skip, limit)
    rows = query.order_by(Fornecedor.id.desc()).offset(skip).limit(limit).all()
    return _mascarar(rows, current_user)


@router.get("/{fornecedor_id}", response_model=FornecedorResponse)
def get_fornecedor(fornecedor_id: int, db: Session = Depends(get_db), current_user=Depends(require_usuario_or_above)):
    try:
        return _mascarar([FornecedorService(db).get(fornecedor_id)], current_user)[0]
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
