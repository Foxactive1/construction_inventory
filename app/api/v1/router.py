# app/api/v1/router.py
from fastapi import APIRouter

from app.api.v1.endpoints import (
    perfis,
    usuarios,
    obras,
    materiais,
    estoque,
    movimentacoes,
    solicitacoes,
    pedidos,
    fornecedores,
    inventario,
    auditoria,
    auth,  # <-- NOVO
)

router = APIRouter(prefix="/api/v1")

# Autenticação
router.include_router(auth.router, prefix="/auth", tags=["Autenticação"])

# Demais recursos
router.include_router(perfis.router, prefix="/perfis", tags=["Perfis"])
router.include_router(usuarios.router, prefix="/usuarios", tags=["Usuários"])
router.include_router(obras.router, prefix="/obras", tags=["Obras"])
router.include_router(materiais.router, prefix="/materiais", tags=["Materiais"])
router.include_router(estoque.router, prefix="/estoque", tags=["Estoque"])
router.include_router(movimentacoes.router, prefix="/movimentacoes", tags=["Movimentações"])
router.include_router(solicitacoes.router, prefix="/solicitacoes", tags=["Solicitações"])
router.include_router(pedidos.router, prefix="/pedidos", tags=["Pedidos"])
router.include_router(fornecedores.router, prefix="/fornecedores", tags=["Fornecedores"])
router.include_router(inventario.router, prefix="/inventario", tags=["Inventário"])
router.include_router(auditoria.router, prefix="/auditoria", tags=["Auditoria"])