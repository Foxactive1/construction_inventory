"""Shared database, authentication and role-based authorization dependencies.

Role levels live in :mod:`app.core.roles` (single source of truth, so
``administrador`` == ``admin`` in deps, endpoints and services alike).
"""
from typing import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.roles import (
    ADMIN_LEVEL,
    GERENTE_LEVEL,
    OPERADOR_LEVEL,
    ROLE_LEVELS,
    USUARIO_LEVEL,
    is_admin_user,
    papel_level,
    role_level,
)
from app.models import Obra, ObraUsuario, Usuario
from app.services import UsuarioService
from app.services.auditoria import definir_usuario_auditoria
from app.services.exceptions import NotFoundError

__all__ = [
    "ROLE_LEVELS",
    "accessible_obra_ids",
    "clamp_pagination",
    "get_current_active_user",
    "get_current_user",
    "get_db",
    "has_obra_access",
    "is_admin",
    "obra_effective_level",
    "obra_ids_with_min_level",
    "require_admin",
    "require_almoxarife_or_above",
    "require_gerente_or_above",
    "require_min_level",
    "require_obra_access",
    "require_obra_gestor",
    "require_obra_level",
    "require_usuario_or_above",
]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def clamp_pagination(skip: int, limit: int) -> tuple[int, int]:
    """Clamp list pagination: skip >= 0, 1 <= limit <= 1000 (item 13)."""
    return max(int(skip), 0), min(max(int(limit), 1), 1000)


def get_usuario_service(db: Session = Depends(get_db)) -> UsuarioService:
    return UsuarioService(db)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    usuario_service: UsuarioService = Depends(get_usuario_service),
) -> Usuario:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not settings.SECRET_KEY:
        raise HTTPException(status_code=503, detail="Autenticação não configurada.")
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    try:
        usuario = usuario_service.get_by_email(subject)
    except NotFoundError:
        raise credentials_exception

    if not usuario.ativo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário inativo.")
    # Audit rows written by services in this request carry this user.
    definir_usuario_auditoria(usuario.id)
    return usuario


def get_current_active_user(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    # Unknown profiles are denied by default even for plain reads:
    # a token for a user whose perfil is not a known role gets nothing.
    if role_level(current_user) < 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Perfil de usuário sem permissões reconhecidas.",
        )
    return current_user


def _role_level(user: Usuario) -> int:
    return role_level(user)


def _require_level(user: Usuario, minimum: int, message: str) -> Usuario:
    if role_level(user) < minimum:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)
    return user


def require_min_level(user: Usuario, minimum: int, message: str) -> Usuario:
    """Inline level check for endpoints that already have the user."""
    return _require_level(user, minimum, message)


def require_usuario_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    return _require_level(current_user, USUARIO_LEVEL, "Permissão insuficiente: perfil usuário ou superior.")


def require_almoxarife_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    return _require_level(current_user, OPERADOR_LEVEL, "Permissão insuficiente: perfil almoxarife ou superior.")


def require_gerente_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    return _require_level(current_user, GERENTE_LEVEL, "Permissão insuficiente: perfil gerente ou superior.")


def require_admin(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    return _require_level(current_user, ADMIN_LEVEL, "Permissão insuficiente: perfil administrador.")


# --- Per-obra isolation -------------------------------------------------
# Admins access every obra. Any other user only accesses obras where they
# are a team member (ObraUsuario) or the designated responsavel. A known
# per-obra papel caps the effective level inside that obra; the
# responsavel counts as gestor of their obra.

def is_admin(user: Usuario) -> bool:
    return is_admin_user(user)


def accessible_obra_ids(db: Session, user: Usuario):
    """None means unrestricted (admin); otherwise the set of obra ids."""
    if is_admin(user):
        return None
    member_ids = {
        row[0]
        for row in db.query(ObraUsuario.obra_id)
        .filter(ObraUsuario.usuario_id == user.id)
        .all()
    }
    responsavel_ids = {
        row[0]
        for row in db.query(Obra.id)
        .filter(Obra.responsavel_id == user.id)
        .all()
    }
    return member_ids | responsavel_ids


def has_obra_access(db: Session, user: Usuario, obra_id) -> bool:
    if obra_id is None:
        return False
    allowed = accessible_obra_ids(db, user)
    return allowed is None or obra_id in allowed


def require_obra_access(db: Session, user: Usuario, obra_id) -> None:
    if not has_obra_access(db, user, obra_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem acesso a esta obra.",
        )


def obra_effective_level(db: Session, user: Usuario, obra_id) -> int:
    """Effective level of ``user`` inside one obra (-1 = no access).

    Admin: 4. Responsavel: at least gestor (3). Member: perfil level
    capped by a known papel (visitante papel => 0 even for an
    almoxarife perfil). Non-member: -1.
    """
    if is_admin(user):
        return ADMIN_LEVEL
    if obra_id is None:
        return -1
    obra = (
        db.query(Obra)
        .options(selectinload(Obra.usuarios))
        .filter(Obra.id == obra_id)
        .first()
    )
    if obra is None:
        return -1
    level = role_level(user)
    if obra.responsavel_id == user.id:
        return max(level, GERENTE_LEVEL)
    membership = next((m for m in obra.usuarios if m.usuario_id == user.id), None)
    if membership is None:
        return -1
    cap = papel_level(membership.papel)
    return min(level, cap) if cap is not None else level


def obra_ids_with_min_level(db: Session, user: Usuario, minimum: int):
    """None = unrestricted (admin); else obra ids where the effective
    level (perfil capped by papel) reaches ``minimum``."""
    if is_admin(user):
        return None
    allowed = accessible_obra_ids(db, user) or set()
    return {
        obra_id
        for obra_id in allowed
        if obra_effective_level(db, user, obra_id) >= minimum
    }


def require_obra_level(db: Session, user: Usuario, obra_id, minimum: int) -> None:
    if obra_effective_level(db, user, obra_id) < minimum:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão suficiente nesta obra.",
        )


def require_obra_gestor(db: Session, user: Usuario, obra_id) -> None:
    """Team/responsavel management: gestor *in this obra* or admin (item 5).

    A gerente perfil who is a plain member of the obra does not manage
    its team; the papel/responsavel link is what counts.
    """
    if is_admin(user):
        return
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if obra is not None and obra.responsavel_id == user.id:
        return
    membership = (
        db.query(ObraUsuario)
        .filter(ObraUsuario.obra_id == obra_id, ObraUsuario.usuario_id == user.id)
        .first()
    )
    if membership is not None and (papel_level(membership.papel) or 0) >= GERENTE_LEVEL:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Somente o gestor desta obra ou um administrador pode gerenciar a equipe.",
    )
