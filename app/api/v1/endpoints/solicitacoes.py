# app/api/v1/endpoints/solicitacoes.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import logging

from app.api.deps import (
    clamp_pagination,
    get_db,
    get_current_active_user,
    is_admin,
    obra_ids_with_min_level,
    require_gerente_or_above,
    require_almoxarife_or_above,
    require_obra_access,
    require_obra_level,
    require_usuario_or_above,
)
from app.core.roles import GERENTE_LEVEL, OPERADOR_LEVEL, role_level
from app.schemas import SolicitacaoMaterialCreate, SolicitacaoMaterialUpdate, SolicitacaoMaterialResponse
from app.services import SolicitacaoService
from app.models.solicitacao import SolicitacaoMaterial
from app.models.solicitacao import StatusSolicitacao
from app.services.exceptions import InsufficientStockError, NotFoundError, InvalidStatusTransitionError, ValidationError

logger = logging.getLogger("solicitacoes")

router = APIRouter()

@router.get("/", response_model=List[SolicitacaoMaterialResponse])
def list_solicitacoes(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Lista solicitações de material."""
    service = SolicitacaoService(db)
    skip, limit = clamp_pagination(skip, limit)
    if is_admin(current_user):
        return service.get_all(skip=skip, limit=limit)
    if role_level(current_user) >= OPERADOR_LEVEL:
        allowed = obra_ids_with_min_level(db, current_user, OPERADOR_LEVEL)
        return (
            db.query(SolicitacaoMaterial)
            .filter(SolicitacaoMaterial.obra_id.in_(allowed))
            .order_by(SolicitacaoMaterial.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
    return (
        db.query(SolicitacaoMaterial)
        .filter(SolicitacaoMaterial.usuario_id == current_user.id)
        .order_by(SolicitacaoMaterial.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

@router.get("/{solicitacao_id}", response_model=SolicitacaoMaterialResponse)
def get_solicitacao(
    solicitacao_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Obtém uma solicitação por ID."""
    service = SolicitacaoService(db)
    try:
        solicitacao = service.get(solicitacao_id)
        if solicitacao.usuario_id != current_user.id and not (
            role_level(current_user) >= OPERADOR_LEVEL
            and solicitacao.obra_id in (obra_ids_with_min_level(db, current_user, OPERADOR_LEVEL) or set())
            or is_admin(current_user)
        ):
            raise HTTPException(status_code=403, detail="Você não tem acesso a esta solicitação.")
        return solicitacao
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=SolicitacaoMaterialResponse, status_code=status.HTTP_201_CREATED)
def create_solicitacao(
    data: SolicitacaoMaterialCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_usuario_or_above),
):
    """Cria uma nova solicitação de material."""
    require_obra_access(db, current_user, data.obra_id)
    service = SolicitacaoService(db)
    try:
        payload = data.model_copy(update={"usuario_id": current_user.id, "status": StatusSolicitacao.PENDENTE, "aprovado_por": None})
        solicitacao = service.create(payload)
        logger.info(f"Solicitação {solicitacao.id} criada por {current_user.email}")
        return solicitacao
    except NotFoundError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.put("/{solicitacao_id}", response_model=SolicitacaoMaterialResponse)
def update_solicitacao(
    solicitacao_id: int,
    data: SolicitacaoMaterialUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Atualiza uma solicitação."""
    service = SolicitacaoService(db)
    try:
        # CORREÇÃO: Verificar se o usuário é o criador ou admin
        solicitacao = service.get(solicitacao_id)
        if solicitacao.usuario_id != current_user.id and not is_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode editar suas próprias solicitações."
            )
        result = service.update(solicitacao_id, data)
        logger.info(f"Solicitação {solicitacao_id} atualizada por {current_user.email}")
        return result
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{solicitacao_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_solicitacao(
    solicitacao_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Remove uma solicitação."""
    service = SolicitacaoService(db)
    try:
        # CORREÇÃO: Verificar se o usuário é o criador ou admin
        solicitacao = service.get(solicitacao_id)
        if solicitacao.usuario_id != current_user.id and not is_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode excluir suas próprias solicitações."
            )
        
        raise HTTPException(status_code=409, detail="Solicitações são registros históricos e não podem ser excluídas.")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

# Ações especiais - com verificação de permissões

@router.post("/{solicitacao_id}/aprovar", response_model=SolicitacaoMaterialResponse)
def aprovar_solicitacao(
    solicitacao_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),  # CORREÇÃO: Requer gerente+
):
    """Aprova uma solicitação. Requer perfil de gerente ou superior."""
    service = SolicitacaoService(db)
    try:
        obra_id = service.get(solicitacao_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, GERENTE_LEVEL)
        result = service.aprovar(solicitacao_id, current_user.id)
        logger.info(
            f"Solicitação {solicitacao_id} aprovada por {current_user.email}"
        )
        return result
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{solicitacao_id}/recusar", response_model=SolicitacaoMaterialResponse)
def recusar_solicitacao(
    solicitacao_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),  # CORREÇÃO: Requer gerente+
):
    """Recusa uma solicitação. Requer perfil de gerente ou superior."""
    service = SolicitacaoService(db)
    try:
        obra_id = service.get(solicitacao_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, GERENTE_LEVEL)
        result = service.recusar(solicitacao_id, current_user.id)
        logger.info(
            f"Solicitação {solicitacao_id} recusada por {current_user.email}"
        )
        return result
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{solicitacao_id}/atender", response_model=SolicitacaoMaterialResponse)
def atender_solicitacao(
    solicitacao_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),  # CORREÇÃO: Requer almoxarife+
):
    """
    Atende uma solicitação. 
    CORREÇÃO: Requer almoxarife ou superior e passa current_user.id.
    """
    service = SolicitacaoService(db)
    try:
        # Same per-obra isolation as aprovar/recusar: fulfilling deducts
        # stock, so an almoxarife from another obra must not reach it.
        obra_id = service.get(solicitacao_id).obra_id
        require_obra_access(db, current_user, obra_id)
        require_obra_level(db, current_user, obra_id, OPERADOR_LEVEL)
        result = service.atender(solicitacao_id, current_user.id)
        logger.info(
            f"Solicitação {solicitacao_id} atendida por {current_user.email}"
        )
        return result
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))
