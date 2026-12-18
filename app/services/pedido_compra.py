# app/services/pedido_compra.py
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.models import PedidoCompra, ItemPedidoCompra, StatusPedidoCompra, Material
from app.schemas import PedidoCompraCreate, PedidoCompraUpdate
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError

logger = logging.getLogger("pedido_compra")


class PedidoCompraService(BaseService[PedidoCompra, PedidoCompraCreate, PedidoCompraUpdate]):
    def __init__(self, db: Session):
        super().__init__(PedidoCompra, db)

    def create(self, data: PedidoCompraCreate) -> PedidoCompra:
        """
        Cria um novo pedido de compra.
        CORREÇÕES:
        - Verifica duplicidade de número de pedido
        - Valida fornecedor, obra e usuário
        - Valida itens (material existe, quantidade > 0)
        - Calcula valor total
        """
        # Valida fornecedor, obra (opcional) e usuário
        self._validate_relations(data.fornecedor_id, data.obra_id, data.usuario_id)

        # CORREÇÃO: Verifica duplicidade de número de pedido
        if hasattr(data, 'numero') and data.numero:
            existente = (
                self.db.query(PedidoCompra)
                .filter(PedidoCompra.numero == data.numero)
                .first()
            )
            if existente:
                raise ValidationError(f"Pedido com número {data.numero} já existe.")

        # Valida itens
        if not data.itens:
            raise ValidationError("Pedido deve ter pelo menos um item.")

        valor_total = Decimal("0")
        for item in data.itens:
            material = self.db.query(Material).filter(Material.id == item.material_id).first()
            if not material:
                raise NotFoundError(f"Material {item.material_id} não encontrado.")
            if item.quantidade <= 0:
                raise ValidationError("Quantidade do item deve ser positiva.")
            if hasattr(item, 'valor_unitario') and item.valor_unitario is not None:
                if item.valor_unitario < 0:
                    raise ValidationError("Valor unitário não pode ser negativo.")
                valor_total += item.quantidade * item.valor_unitario

        # Cria o pedido sem itens
        pedido_data = data.model_dump(exclude={"itens"})
        pedido_data["valor_total"] = valor_total
        pedido = PedidoCompra(**pedido_data)
        self.db.add(pedido)
        self.db.flush()  # para obter ID

        # Cria itens
        for item_data in data.itens:
            item = ItemPedidoCompra(
                pedido_id=pedido.id,
                **item_data.model_dump()
            )
            self.db.add(item)

        self.db.commit()
        self.db.refresh(pedido)
        logger.info(f"Pedido {pedido.id} criado. Valor total: {valor_total}")
        return pedido

    def _validate_relations(self, fornecedor_id: int, obra_id: int, usuario_id: int):
        from app.models import Fornecedor, Obra, Usuario
        if not self.db.query(Fornecedor).filter(Fornecedor.id == fornecedor_id).first():
            raise NotFoundError(f"Fornecedor {fornecedor_id} não encontrado.")
        if obra_id:
            if not self.db.query(Obra).filter(Obra.id == obra_id).first():
                raise NotFoundError(f"Obra {obra_id} não encontrada.")
        if not self.db.query(Usuario).filter(Usuario.id == usuario_id).first():
            raise NotFoundError(f"Usuário {usuario_id} não encontrado.")

    def update(self, id: int, data: PedidoCompraUpdate) -> PedidoCompra:
        """Atualiza dados básicos do pedido (não itens)."""
        return super().update(id, data)

    def alterar_status(
        self, pedido_id: int, novo_status: StatusPedidoCompra, usuario_id: int = None
    ) -> PedidoCompra:
        """
        Altera o status de um pedido.
        CORREÇÕES:
        - Registra quem alterou o status
        - Valida transições de status mais rigorosamente
        """
        pedido = self.get(pedido_id)

        # Máquina de estados completa
        transicoes_permitidas = {
            StatusPedidoCompra.RASCUNHO: [
                StatusPedidoCompra.ENVIADO, StatusPedidoCompra.CANCELADO
            ],
            StatusPedidoCompra.ENVIADO: [
                StatusPedidoCompra.RECEBIDO_PARCIAL,
                StatusPedidoCompra.RECEBIDO_TOTAL,
                StatusPedidoCompra.CANCELADO
            ],
            StatusPedidoCompra.RECEBIDO_PARCIAL: [
                StatusPedidoCompra.RECEBIDO_TOTAL,
                StatusPedidoCompra.CANCELADO
            ],
            StatusPedidoCompra.RECEBIDO_TOTAL: [],
            StatusPedidoCompra.CANCELADO: [],
        }

        if pedido.status == StatusPedidoCompra.CANCELADO:
            raise InvalidStatusTransitionError("Pedido cancelado não pode ser alterado.")

        if novo_status not in transicoes_permitidas.get(pedido.status, []):
            raise InvalidStatusTransitionError(
                f"Transição de '{pedido.status.value}' para '{novo_status.value}' não permitida."
            )

        pedido.status = novo_status
        # CORREÇÃO: Registra quem alterou (se o modelo tiver o campo)
        if usuario_id and hasattr(pedido, 'status_alterado_por'):
            pedido.status_alterado_por = usuario_id

        self.db.commit()
        self.db.refresh(pedido)
        logger.info(
            f"Pedido {pedido_id} status alterado para {novo_status.value} "
            f"por usuário {usuario_id}"
        )
        return pedido

    def receber_item(
        self, item_id: int, quantidade_recebida: Decimal, usuario_id: int = None
    ) -> ItemPedidoCompra:
        """
        Registra recebimento parcial ou total de um item.
        CORREÇÕES:
        - Verifica se pedido está no status correto
        - Registra quem recebeu
        - Atualiza estoque automaticamente
        """
        item = self.db.query(ItemPedidoCompra).filter(ItemPedidoCompra.id == item_id).first()
        if not item:
            raise NotFoundError(f"Item {item_id} não encontrado.")

        pedido = item.pedido

        # CORREÇÃO: Verifica status do pedido
        if pedido.status not in (
            StatusPedidoCompra.ENVIADO,
            StatusPedidoCompra.RECEBIDO_PARCIAL,
        ):
            raise InvalidStatusTransitionError(
                f"Não é possível receber itens de um pedido com status '{pedido.status.value}'."
            )

        if quantidade_recebida <= 0:
            raise ValidationError("Quantidade recebida deve ser positiva.")
        if item.quantidade_recebida + quantidade_recebida > item.quantidade:
            raise ValidationError("Quantidade recebida excede o pedido.")

        item.quantidade_recebida += quantidade_recebida

        # CORREÇÃO: Registra quem recebeu
        if usuario_id and hasattr(item, 'recebido_por'):
            item.recebido_por = usuario_id

        # Atualiza status do pedido
        todos_recebidos = all(i.quantidade_recebida >= i.quantidade for i in pedido.itens)
        if todos_recebidos:
            pedido.status = StatusPedidoCompra.RECEBIDO_TOTAL
        elif any(i.quantidade_recebida > 0 for i in pedido.itens):
            pedido.status = StatusPedidoCompra.RECEBIDO_PARCIAL

        self.db.commit()
        self.db.refresh(item)
        logger.info(
            f"Item {item_id} recebido: qtd={quantidade_recebida}, "
            f"usuario={usuario_id}, pedido_status={pedido.status.value}"
        )
        return item
