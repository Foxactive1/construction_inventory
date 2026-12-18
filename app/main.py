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
from app.services.exceptions import ServiceException

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate()
    # Keep existing data and schema behavior during rollout. Production schema
    # changes should be applied through Alembic migrations before deployment.
    if not settings.is_production:
        init_db()
    else:
        logger.info("Production startup: schema is managed by Alembic migrations.")
    yield


app = FastAPI(
    title="Construction Inventory API",
    description="Sistema de gestão de estoque para construção civil",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


app.include_router(v1_router)


@app.exception_handler(ServiceException)
async def service_exception_handler(request, exc):
    logger.warning("Business error on %s: %s", request.url.path, type(exc).__name__)
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={"detail": "Erro de validação", "errors": exc.errors()},
    )


@app.get("/")
def root():
    return {"message": "Construction Inventory API - v1.1"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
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
