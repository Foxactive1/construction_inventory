# app/api/deps.py
from app.models import Usuario, Perfil
from typing import Generator, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from datetime import datetime, timezone

from app.core.database import SessionLocal
from app.core.config import settings
from app.services import UsuarioService
from app.services.exceptions import NotFoundError, ValidationError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_usuario_service(db: Session = Depends(get_db)) -> UsuarioService:
    return UsuarioService(db)

def get_current_user(
    token: str = Depends(oauth2_scheme),
    usuario_service: UsuarioService = Depends(get_usuario_service),
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    try:
        usuario = usuario_service.get_by_email(email)
    except NotFoundError:
        raise credentials_exception

    if not usuario.ativo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário inativo")
    return usuario

def get_current_active_user(
    current_user = Depends(get_current_user),
):
    return current_user

# ===== PERMISSÕES =====
def require_almoxarife_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    NIVEL_PERFIL = {
        "visitante": 0,
        "usuario": 1,
        "almoxarife": 2,
        "admin": 3,
    }
    perfil_nome = current_user.perfil.nome.lower()
    nivel = NIVEL_PERFIL.get(perfil_nome, 0)
    if nivel < 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissão insuficiente. Necessário perfil almoxarife ou superior.",
        )
    return current_user

def require_gerente_or_above(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    NIVEL_PERFIL = {
        "visitante": 0,
        "usuario": 1,
        "almoxarife": 2,
        "admin": 3,
    }
    perfil_nome = current_user.perfil.nome.lower()
    nivel = NIVEL_PERFIL.get(perfil_nome, 0)
    if nivel < 3:  # ajuste conforme necessidade
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissão insuficiente. Necessário perfil gerente ou superior.",
        )
    return current_user

def require_admin(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    NIVEL_PERFIL = {
        "visitante": 0,
        "usuario": 1,
        "almoxarife": 2,
        "admin": 3,
    }
    perfil_nome = current_user.perfil.nome.lower()
    nivel = NIVEL_PERFIL.get(perfil_nome, 0)
    if nivel != 3:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissão insuficiente. Necessário perfil administrador.",
        )
    return current_user