# app/api/v1/endpoints/estoque.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from decimal import Decimal

from app.api.deps import accessible_obra_ids, get_db, get_current_active_user, require_admin, require_obra_access
from app.models import Estoque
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
    allowed = accessible_obra_ids(db, current_user)
    query = db.query(Estoque)
    if allowed is not None:
        query = query.filter(Estoque.obra_id.in_(allowed))
    return (
        query.order_by(Estoque.id.desc())
        .offset(max(skip, 0))
        .limit(min(max(limit, 1), 1000))
        .all()
    )

@router.get("/por-obra-material/", response_model=EstoqueResponse)
def get_estoque_by_obra_material(
    obra_id: int,
    material_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    require_obra_access(db, current_user, obra_id)
    service = EstoqueService(db)
    try:
        return service.get_by_obra_material(obra_id, material_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{estoque_id}", response_model=EstoqueResponse)
def get_estoque(
    estoque_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    service = EstoqueService(db)
    try:
        estoque = service.get(estoque_id)
        require_obra_access(db, current_user, estoque.obra_id)
        return estoque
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