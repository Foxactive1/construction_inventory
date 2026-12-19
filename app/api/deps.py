"""Shared database, authentication and role-based authorization dependencies."""
from typing import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Obra, ObraUsuario, Usuario
from app.services import UsuarioService
from app.services.auditoria import definir_usuario_auditoria
from app.services.exceptions import NotFoundError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        SessionLocal.remove()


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
    return current_user


# Unknown/missing profiles are denied by default (least privilege).
ROLE_LEVELS = {
    "visitante": 0,
    "usuario": 1,
    "almoxarife": 2,
    "gerente": 3,
    "gestor": 3,
    "operador": 2,
    "admin": 4,
    "administrador": 4,
}


def _role_level(user: Usuario) -> int:
    profile = getattr(user, "perfil", None)
    role_name = getattr(profile, "nome", "") if profile else ""
    return ROLE_LEVELS.get(str(role_name).strip().lower(), -1)


def _require_level(user: Usuario, minimum: int, message: str) -> Usuario:
    if _role_level(user) < minimum:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)
    return user


def require_almoxarife_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    return _require_level(current_user, 2, "Permissão insuficiente: perfil almoxarife ou superior.")


def require_gerente_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    return _require_level(current_user, 3, "Permissão insuficiente: perfil gerente ou superior.")


def require_admin(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    return _require_level(current_user, 4, "Permissão insuficiente: perfil administrador.")


# --- Per-obra isolation -------------------------------------------------
# Admins access every obra. Any other user only accesses obras where they
# are a team member (ObraUsuario) or the designated responsavel. Unknown
# profiles keep the deny-by-default behavior of the role checks above.

def is_admin(user: Usuario) -> bool:
    return _role_level(user) >= 4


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
