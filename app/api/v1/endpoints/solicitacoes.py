# app/api/v1/endpoints/solicitacoes.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import logging

from app.api.deps import (
    accessible_obra_ids,
    get_db,
    get_current_active_user,
    has_obra_access,
    is_admin,
    require_gerente_or_above,
    require_almoxarife_or_above,
    require_obra_access,
)
from app.schemas import SolicitacaoMaterialCreate, SolicitacaoMaterialUpdate, SolicitacaoMaterialResponse
from app.services import SolicitacaoService
from app.models.solicitacao import SolicitacaoMaterial
from app.models.solicitacao import StatusSolicitacao
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError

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
    role = (current_user.perfil.nome if current_user.perfil else "").lower()
    if is_admin(current_user):
        return service.get_all(skip=skip, limit=limit)
    if role in {"gerente", "gestor", "almoxarife", "operador"}:
        allowed = accessible_obra_ids(db, current_user)
        return (
            db.query(SolicitacaoMaterial)
            .filter(SolicitacaoMaterial.obra_id.in_(allowed))
            .order_by(SolicitacaoMaterial.id.desc())
            .offset(max(skip, 0))
            .limit(min(max(limit, 1), 1000))
            .all()
        )
    return (
        db.query(SolicitacaoMaterial)
        .filter(SolicitacaoMaterial.usuario_id == current_user.id)
        .order_by(SolicitacaoMaterial.id.desc())
        .offset(max(skip, 0))
        .limit(min(max(limit, 1), 1000))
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
        role = (current_user.perfil.nome if current_user.perfil else "").lower()
        if solicitacao.usuario_id != current_user.id and not (
            role in {"admin", "gerente", "gestor", "almoxarife", "operador"}
            and has_obra_access(db, current_user, solicitacao.obra_id)
        ):
            raise HTTPException(status_code=403, detail="Você não tem acesso a esta solicitação.")
        return solicitacao
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=SolicitacaoMaterialResponse, status_code=status.HTTP_201_CREATED)
def create_solicitacao(
    data: SolicitacaoMaterialCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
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
        if solicitacao.usuario_id != current_user.id and (
            not hasattr(current_user, 'perfil') or 
            (current_user.perfil.nome if current_user.perfil else "").lower() != "admin"
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode editar suas próprias solicitações."
            )
        
        if solicitacao.status.value != "pendente" and (current_user.perfil.nome if current_user.perfil else "").lower() != "admin":
            raise HTTPException(status_code=409, detail="Somente solicitações pendentes podem ser editadas.")
        if (current_user.perfil.nome if current_user.perfil else "").lower() != "admin":
            data = data.model_copy(update={
                "usuario_id": solicitacao.usuario_id,
                "obra_id": solicitacao.obra_id,
                "status": solicitacao.status,
                "aprovado_por": solicitacao.aprovado_por,
            })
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
        if solicitacao.usuario_id != current_user.id and (
            not hasattr(current_user, 'perfil') or 
            current_user.perfil.nome.lower() != "admin"
        ):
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
        require_obra_access(db, current_user, service.get(solicitacao_id).obra_id)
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
        require_obra_access(db, current_user, service.get(solicitacao_id).obra_id)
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
        require_obra_access(db, current_user, service.get(solicitacao_id).obra_id)
        result = service.atender(solicitacao_id, current_user.id)
        logger.info(
            f"Solicitação {solicitacao_id} atendida por {current_user.email}"
        )
        return result
    except (NotFoundError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))
