# app/api/v1/endpoints/estoque.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from decimal import Decimal

from app.api.deps import (
    accessible_obra_ids,
    clamp_pagination,
    get_db,
    require_admin,
    obra_ids_with_min_level,
    require_obra_access,
    require_usuario_or_above,
    require_obra_level,
)
from app.core.roles import OPERADOR_LEVEL, USUARIO_LEVEL, role_level
from app.models import Estoque
from app.schemas import EstoqueCreate, EstoqueUpdate, EstoqueResponse
from app.services import EstoqueService
from app.services.exceptions import NotFoundError, DuplicateError

router = APIRouter()


def _mascarar(rows, current_user):
    """custo_medio is sensitive: below operador it leaves as null."""
    if role_level(current_user) >= OPERADOR_LEVEL:
        return rows
    mascarados = []
    for row in rows:
        dados = EstoqueResponse.model_validate(row).model_dump()
        dados["custo_medio"] = None
        mascarados.append(dados)
    return mascarados

@router.get("/", response_model=List[EstoqueResponse])
def list_estoques(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(require_usuario_or_above),
):
    allowed = obra_ids_with_min_level(db, current_user, USUARIO_LEVEL)
    query = db.query(Estoque)
    if allowed is not None:
        query = query.filter(Estoque.obra_id.in_(allowed))
    skip, limit = clamp_pagination(skip, limit)
    rows = query.order_by(Estoque.id.desc()).offset(skip).limit(limit).all()
    return _mascarar(rows, current_user)

@router.get("/por-obra-material/", response_model=EstoqueResponse)
def get_estoque_by_obra_material(
    obra_id: int,
    material_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_usuario_or_above),
):
    require_obra_access(db, current_user, obra_id)
    require_obra_level(db, current_user, obra_id, USUARIO_LEVEL)
    service = EstoqueService(db)
    try:
        return _mascarar([service.get_by_obra_material(obra_id, material_id)], current_user)[0]
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{estoque_id}", response_model=EstoqueResponse)
def get_estoque(
    estoque_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_usuario_or_above),
):
    service = EstoqueService(db)
    try:
        estoque = service.get(estoque_id)
        require_obra_access(db, current_user, estoque.obra_id)
        require_obra_level(db, current_user, estoque.obra_id, USUARIO_LEVEL)
        return _mascarar([estoque], current_user)[0]
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/", response_model=EstoqueResponse, status_code=status.HTTP_201_CREATED)
def create_estoque(
    data: EstoqueCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    raise HTTPException(
        status_code=409,
        detail="Crie saldos por meio de movimentações de entrada para manter o razão de estoque íntegro.",
    )

@router.put("/{estoque_id}", response_model=EstoqueResponse)
def update_estoque(
    estoque_id: int,
    data: EstoqueUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    raise HTTPException(
        status_code=409,
        detail="Alterações de saldo devem ser registradas como movimentações ou ajustes de inventário.",
    )

@router.delete("/{estoque_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_estoque(
    estoque_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = EstoqueService(db)
    raise HTTPException(status_code=409, detail="Saldos não podem ser excluídos. Registre um ajuste de inventário para preservar a auditoria.")