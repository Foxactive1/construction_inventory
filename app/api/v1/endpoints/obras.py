# app/api/v1/endpoints/obras.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.deps import (
    accessible_obra_ids,
    clamp_pagination,
    get_db,
    get_current_active_user,
    is_admin,
    obra_effective_level,
    require_gerente_or_above,
    require_obra_access,
    require_obra_gestor,
)
from app.core.roles import OPERADOR_LEVEL, papel_level
from app.schemas import ObraCreate, ObraUpdate, ObraResponse, ObraUsuarioCreate, ObraUsuarioResponse
from app.services import ObraService
from app.models import Obra, ObraUsuario, Usuario
from app.services.auditoria import registrar_auditoria
from app.services.exceptions import NotFoundError, DuplicateError, ValidationError

router = APIRouter()

@router.get("/", response_model=List[ObraResponse])
def list_obras(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    allowed = accessible_obra_ids(db, current_user)
    query = db.query(Obra)
    if allowed is not None:
        query = query.filter(Obra.id.in_(allowed))
    skip, limit = clamp_pagination(skip, limit)
    return query.order_by(Obra.id.desc()).offset(skip).limit(limit).all()

@router.get("/{obra_id}", response_model=ObraResponse)
def get_obra(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    require_obra_access(db, current_user, obra_id)
    service = ObraService(db)
    try:
        return service.get(obra_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/", response_model=ObraResponse, status_code=status.HTTP_201_CREATED)
def create_obra(
    data: ObraCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    service = ObraService(db)
    try:
        # Atomic: obra + creator-as-gestor membership, one commit.
        return service.create(data, criador_id=current_user.id)
    except (NotFoundError, DuplicateError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{obra_id}", response_model=ObraResponse)
def update_obra(
    obra_id: int,
    data: ObraUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    require_obra_access(db, current_user, obra_id)
    if "responsavel_id" in data.model_fields_set:
        # Changing the responsavel is team management (item 5).
        require_obra_gestor(db, current_user, obra_id)
    service = ObraService(db)
    try:
        return service.update(obra_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/{obra_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_obra(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    require_obra_access(db, current_user, obra_id)
    require_obra_gestor(db, current_user, obra_id)
    try:
        ObraService(db).delete(obra_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except (ValidationError, DuplicateError) as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.get("/{obra_id}/usuarios", response_model=List[ObraUsuarioResponse])
def list_obra_usuarios(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    require_obra_access(db, current_user, obra_id)
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(status_code=404, detail="Obra não encontrada.")
    rows = (
        db.query(ObraUsuario, Usuario)
        .join(Usuario, Usuario.id == ObraUsuario.usuario_id)
        .filter(ObraUsuario.obra_id == obra_id)
        .order_by(Usuario.nome.asc())
        .all()
    )
    # Emails are sensitive: only operador+ effective level sees them.
    ve_emails = obra_effective_level(db, current_user, obra_id) >= OPERADOR_LEVEL
    return [
        {
            "id": membership.id,
            "obra_id": membership.obra_id,
            "usuario_id": membership.usuario_id,
            "papel": membership.papel,
            "usuario_nome": user.nome,
            "usuario_email": user.email if ve_emails else "",
        }
        for membership, user in rows
    ]


@router.post("/{obra_id}/usuarios", response_model=ObraUsuarioResponse, status_code=status.HTTP_201_CREATED)
def add_obra_usuario(
    obra_id: int,
    data: ObraUsuarioCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    require_obra_access(db, current_user, obra_id)
    require_obra_gestor(db, current_user, obra_id)
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(status_code=404, detail="Obra não encontrada.")
    usuario = db.query(Usuario).filter(Usuario.id == data.usuario_id, Usuario.ativo.is_(True)).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário ativo não encontrado.")
    exists = db.query(ObraUsuario).filter(
        ObraUsuario.obra_id == obra_id,
        ObraUsuario.usuario_id == data.usuario_id,
    ).first()
    if exists:
        raise HTTPException(status_code=409, detail="Este usuário já está vinculado à obra.")
    membership = ObraUsuario(obra_id=obra_id, usuario_id=data.usuario_id, papel=data.papel)
    db.add(membership)
    try:
        db.flush()
        registrar_auditoria(
            db, entidade="ObraUsuario", entidade_id=membership.id,
            acao="CRIAR", usuario_id=current_user.id,
            dados_depois={"obra_id": obra_id, "usuario_id": data.usuario_id,
                          "papel": data.papel},
        )
        db.commit()
        db.refresh(membership)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Não foi possível duplicar o vínculo do usuário.")
    return {
        "id": membership.id,
        "obra_id": membership.obra_id,
        "usuario_id": membership.usuario_id,
        "papel": membership.papel,
        "usuario_nome": usuario.nome,
        "usuario_email": usuario.email,
    }


@router.delete("/{obra_id}/usuarios/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_obra_usuario(
    obra_id: int,
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_gerente_or_above),
):
    require_obra_access(db, current_user, obra_id)
    require_obra_gestor(db, current_user, obra_id)
    membership = db.query(ObraUsuario).filter(
        ObraUsuario.obra_id == obra_id,
        ObraUsuario.usuario_id == usuario_id,
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado.")
    if (papel_level(membership.papel) or 0) >= 3 and not is_admin(current_user):
        gestores = [
            m for m in db.query(ObraUsuario).filter(ObraUsuario.obra_id == obra_id).all()
            if (papel_level(m.papel) or 0) >= 3
        ]
        obra = db.query(Obra).filter(Obra.id == obra_id).first()
        responsavel_gestor = obra is not None and obra.responsavel_id not in (None, usuario_id)
        if len(gestores) <= 1 and not responsavel_gestor:
            raise HTTPException(
                status_code=409,
                detail="Não é possível remover o último gestor da obra.",
            )
    registrar_auditoria(
        db, entidade="ObraUsuario", entidade_id=membership.id,
        acao="EXCLUIR", usuario_id=current_user.id,
        dados_antes={"obra_id": obra_id, "usuario_id": usuario_id,
                     "papel": membership.papel},
    )
    db.delete(membership)
    db.commit()
    return None
