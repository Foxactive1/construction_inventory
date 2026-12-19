# app/api/v1/endpoints/auth.py
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta, datetime, timezone
from jose import jwt

from app.api.deps import get_db
from app.core.config import settings
from app.schemas import Token
from app.services import UsuarioService
from app.services.exceptions import ValidationError

router = APIRouter()

@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    service = UsuarioService(db)
    try:
        usuario = service.authenticate(form_data.username, form_data.password)
    except ValidationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = jwt.encode(
        {
            "sub": usuario.email,
            # uid lets the audit middleware attribute writes to the user
            # without a database lookup; older tokens simply lack it.
            "uid": usuario.id,
            "exp": datetime.now(timezone.utc) + access_token_expires,
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    return {"access_token": access_token, "token_type": "bearer"}