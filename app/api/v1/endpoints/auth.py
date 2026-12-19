# app/api/v1/endpoints/auth.py
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core import rate_limit
from app.core.config import settings
from app.schemas import Token
from app.services import UsuarioService
from app.services.exceptions import ValidationError
from app.services.usuario import normalize_email

router = APIRouter()


def _client_ip(request: Request) -> str:
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded.strip():
            return forwarded.split(",", 1)[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    if not settings.SECRET_KEY:
        raise HTTPException(status_code=503, detail="Autenticação não configurada.")
    ip = _client_ip(request)
    email = normalize_email(form_data.username)
    # Rate limit per (IP, email): see app/core/rate_limit.py for policy.
    retry_after = rate_limit.retry_after_seconds(ip, email)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de login. Aguarde e tente novamente.",
            headers={"Retry-After": str(retry_after)},
        )
    service = UsuarioService(db)
    try:
        usuario = service.authenticate(email, form_data.password)
    except ValidationError:
        rate_limit.record_failure(ip, email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    rate_limit.record_success(ip, email)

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
