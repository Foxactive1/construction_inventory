# app/api/v1/endpoints/movimentacoes.py
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_almoxarife_or_above
from app.schemas import MovimentacaoEstoqueCreate, MovimentacaoEstoqueResponse
from app.services import EstoqueService
from app.services.exceptions import (
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)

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
    service = EstoqueService(db)
    try:
        # O serviço já espera mov_data com obra_id e material_id
        return service.movimentar(data, current_user.id)
    except (NotFoundError, InsufficientStockError, ValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # Loga no terminal do servidor
        print(f"ERRO NO ENDPOINT: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        # Retorna detalhe do erro (apenas para depuração)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Erro interno: {type(e).__name__}: {str(e)}"},
        )