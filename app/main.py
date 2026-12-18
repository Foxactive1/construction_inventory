# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.core.database import init_db
from app.services.exceptions import ServiceException

app = FastAPI(
    title="Construction Inventory API",
    description="Sistema de gestão de estoque para construção civil",
    version="1.0.0",
)

# Configuração CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, restrinja os domínios
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicialização do banco de dados (cria tabelas se não existirem)
@app.on_event("startup")
def startup():
    init_db()

# Inclusão das rotas
app.include_router(v1_router)

# Tratamento de exceções customizadas
@app.exception_handler(ServiceException)
def service_exception_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)}
    )

@app.exception_handler(RequestValidationError)
def validation_exception_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={"detail": "Erro de validação", "errors": exc.errors()}
    )

@app.get("/")
def root():
    return {"message": "Construction Inventory API - v1"}

@app.get("/health")
def health():
    return {"status": "ok"}