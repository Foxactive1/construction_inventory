# app/schemas/__init__.py
from .perfil import PerfilBase, PerfilCreate, PerfilUpdate, PerfilResponse
from .usuario import UsuarioBase, UsuarioCreate, UsuarioUpdate, UsuarioResponse
from .obra import ObraBase, ObraCreate, ObraUpdate, ObraResponse
from .material import (
    CategoriaMaterialBase, CategoriaMaterialCreate, CategoriaMaterialUpdate, CategoriaMaterialResponse,
    UnidadeMedidaBase, UnidadeMedidaCreate, UnidadeMedidaUpdate, UnidadeMedidaResponse,
    MaterialBase, MaterialCreate, MaterialUpdate, MaterialResponse,
    FornecedorBase, FornecedorCreate, FornecedorUpdate, FornecedorResponse,
)
from .estoque import EstoqueBase, EstoqueCreate, EstoqueUpdate, EstoqueResponse
from .movimentacao import MovimentacaoEstoqueBase, MovimentacaoEstoqueCreate, MovimentacaoEstoqueUpdate, MovimentacaoEstoqueResponse
from .solicitacao import SolicitacaoMaterialBase, SolicitacaoMaterialCreate, SolicitacaoMaterialUpdate, SolicitacaoMaterialResponse
from .pedido_compra import (
    PedidoCompraBase, PedidoCompraCreate, PedidoCompraUpdate, PedidoCompraResponse,
    ItemPedidoCompraBase, ItemPedidoCompraCreate, ItemPedidoCompraUpdate, ItemPedidoCompraResponse,
    StatusAlteracaoRequest,   # NOVO
    RecebimentoRequest,       # NOVO
)
from .inventario import (
    ContagemInventarioBase, ContagemInventarioCreate, ContagemInventarioUpdate, ContagemInventarioResponse,
    ItemContagemInventarioBase, ItemContagemInventarioCreate, ItemContagemInventarioUpdate, ItemContagemInventarioResponse,
)
from .auditoria import AuditoriaBase, AuditoriaCreate, AuditoriaUpdate, AuditoriaResponse
from .token import Token, TokenPayload
from .obra_usuario import ObraUsuarioCreate, ObraUsuarioResponse
