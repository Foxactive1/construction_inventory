# app/api/v1/endpoints/movimentacoes.py
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    require_almoxarife_or_above,
    require_obra_access,
    require_obra_level,
)
from app.core.roles import OPERADOR_LEVEL
from app.schemas import MovimentacaoEstoqueCreate, MovimentacaoEstoqueResponse
from app.services import EstoqueService
from app.services.exceptions import (
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)

logger = logging.getLogger("movimentacoes")
router = APIRouter()


@router.post(
    "/",
    response_model=MovimentacaoEstoqueResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_movimentacao(
    data: MovimentacaoEstoqueCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_almoxarife_or_above),
):
    """Registra uma movimentação no razão de estoque."""
    require_obra_access(db, current_user, data.obra_id)
    require_obra_level(db, current_user, data.obra_id, OPERADOR_LEVEL)
    if data.obra_destino_id is not None:
        require_obra_access(db, current_user, data.obra_destino_id)
        require_obra_level(db, current_user, data.obra_destino_id, OPERADOR_LEVEL)
    service = EstoqueService(db)
    try:
        return service.movimentar(data, current_user.id)
    except (NotFoundError, InsufficientStockError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        # Preserve technical details in server logs, never in the public response.
        logger.exception("Falha ao registrar movimentação de estoque")
        raise HTTPException(
            status_code=500,
            detail="Não foi possível registrar a movimentação. Tente novamente ou contate o suporte.",
        )
