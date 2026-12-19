"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.core.config import settings
from app.core.database import init_db
from app.services.admin_seed import bootstrap_admin_on_startup
from app.services.auditoria import definir_usuario_auditoria
from app.services.exceptions import (
    DuplicateError,
    InsufficientStockError,
    InvalidStatusTransitionError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    ServiceException,
    TransactionError,
    ValidationError,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Fail closed: invalid ENVIRONMENT / unsafe production config
    # aborts startup instead of serving with weakened rules.
    settings.validate()
    # Keep existing data and schema behavior during rollout. Production schema
    # changes should be applied through Alembic migrations before deployment.
    if not settings.is_production:
        init_db()
    else:
        logger.info("Production startup: schema is managed by Alembic migrations.")
    # Render Free has no Shell: with SEED_ADMIN_ON_STARTUP=true the admin
    # is created/promoted here (idempotent). Failure logs loudly but does
    # not take the API down; see app/services/admin_seed.py.
    bootstrap_admin_on_startup()
    yield


def create_app(app_settings=None) -> FastAPI:
    """Build the app; production disables the interactive docs/OpenAPI."""
    cfg = app_settings or settings
    production = cfg.is_production
    application = FastAPI(
        title="Construction Inventory API",
        description="Sistema de gestão de estoque para construção civil",
        version="1.1.0",
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        if production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @application.middleware("http")
    async def audit_user_context(request, call_next):
        """Attribute audit rows to the authenticated user.

        Sync endpoints run in a threadpool with a copy of this context, so
        the ContextVar must be set here (middleware), not in a dependency.
        Best-effort: an absent/invalid/legacy token just leaves it unset;
        authentication itself stays in the dependencies.
        """
        definir_usuario_auditoria(None)
        authorization = request.headers.get("authorization", "")
        if authorization.lower().startswith("bearer ") and settings.SECRET_KEY:
            try:
                from jose import jwt

                payload = jwt.decode(
                    authorization[7:].strip(),
                    settings.SECRET_KEY,
                    algorithms=[settings.ALGORITHM],
                )
                uid = payload.get("uid")
                if isinstance(uid, int):
                    definir_usuario_auditoria(uid)
            except Exception:
                pass
        return await call_next(request)

    application.include_router(v1_router)

    @application.exception_handler(ServiceException)
    async def service_exception_handler(request, exc):
        logger.warning("Business error on %s: %s", request.url.path, type(exc).__name__)
        if isinstance(exc, NotFoundError):
            status_code = 404
        elif isinstance(exc, (DuplicateError, InvalidStatusTransitionError)):
            status_code = 409
        elif isinstance(exc, PermissionDeniedError):
            status_code = 403
        elif isinstance(exc, RateLimitError):
            status_code = 429
        elif isinstance(exc, InsufficientStockError):
            status_code = 400
        elif isinstance(exc, ValidationError):
            status_code = 422
        elif isinstance(exc, TransactionError):
            # Never leak internal transaction details to the client.
            return JSONResponse(
                status_code=500,
                content={"detail": "Erro interno ao processar a solicitação."},
            )
        else:
            status_code = 400
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc):
        # Never echo the submitted input back: it can contain the
        # password (login/user payloads). Only loc/msg/type survive.
        errors = [
            {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
            for err in exc.errors()
        ]
        summary = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}" for err in errors[:3]
        )
        return JSONResponse(
            status_code=422,
            content={"detail": f"Erro de validação: {summary}", "errors": errors},
        )

    @application.get("/")
    def root():
        return {"message": "Construction Inventory API - v1.1"}

    @application.get("/health")
    def health():
        return {"status": "ok"}

    @application.get("/ready")
    def readiness():
        # Liveness is intentionally separate from database readiness checks.
        from sqlalchemy import text

        from app.core.database import engine

        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ready", "database": "ok"}
        except Exception:
            logger.exception("Readiness check failed")
            return JSONResponse(status_code=503, content={"status": "not_ready"})

    return application


app = create_app()
