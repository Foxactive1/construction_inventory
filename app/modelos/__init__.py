# app/models/__init__.py 
from .base import Base

from .usuario import Perfil, Usuario, ObraUsuario
from .obra import Obra, StatusObra
from .material import (
    CategoriaMaterial,
    UnidadeMedida,
    Material,
    Fornecedor,
)
from .estoque import Estoque, MovimentacaoEstoque, TipoMovimentacao
from .solicitacao import SolicitacaoMaterial, StatusSolicitacao
from .pedido_compra import PedidoCompra, ItemPedidoCompra, StatusPedidoCompra
from .inventario import ContagemInventario, ItemContagemInventario, StatusContagem
from .auditoria import Auditoria

# Lista de todos os modelos para facilitar a importação
__all__ = [
    "Base",
    "Perfil",
    "Usuario",
    "ObraUsuario",
    "Obra",
    "StatusObra",
    "CategoriaMaterial",
    "UnidadeMedida",
    "Material",
    "Fornecedor",
    "Estoque",
    "MovimentacaoEstoque",
    "TipoMovimentacao",
    "SolicitacaoMaterial",
    "StatusSolicitacao",
    "PedidoCompra",
    "ItemPedidoCompra",
    "StatusPedidoCompra",
    "ContagemInventario",
    "ItemContagemInventario",
    "StatusContagem",
    "Auditoria",
]
