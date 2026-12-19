# app/services/pedido_compra.py
from decimal import Decimal
import logging

from sqlalchemy.orm import Session

from app.models import (
    PedidoCompra, ItemPedidoCompra, StatusPedidoCompra, Material, Fornecedor, Obra, Usuario,
    TipoMovimentacao,
)
from app.schemas import PedidoCompraCreate, PedidoCompraUpdate, MovimentacaoEstoqueCreate
from app.services.auditoria import registrar_auditoria, snapshot
from app.services.base import BaseService
from app.services.estoque import EstoqueService
from app.services.exceptions import (
    NotFoundError, InvalidStatusTransitionError, ValidationError,
)

logger = logging.getLogger("pedido_compra")


class PedidoCompraService(BaseService[PedidoCompra, PedidoCompraCreate, PedidoCompraUpdate]):
    def __init__(self, db: Session):
        super().__init__(PedidoCompra, db)

    def create(self, data: PedidoCompraCreate) -> PedidoCompra:
        fornecedor = self.db.query(Fornecedor).filter(Fornecedor.id == data.fornecedor_id).first()
        if not fornecedor or not fornecedor.ativo:
            raise NotFoundError("Fornecedor não encontrado ou inativo.")
        if data.obra_id is None:
            raise ValidationError("Informe a obra de destino para permitir o recebimento no estoque.")
        obra = self.db.query(Obra).filter(Obra.id == data.obra_id).first()
        if not obra:
            raise NotFoundError(f"Obra {data.obra_id} não encontrada.")
        usuario = self.db.query(Usuario).filter(Usuario.id == data.usuario_id).first()
        if not usuario or not usuario.ativo:
            raise ValidationError("Usuário responsável pelo pedido inválido ou inativo.")
        if not data.itens:
            raise ValidationError("Pedido deve conter ao menos um item.")
        materiais = [item.material_id for item in data.itens]
        if len(set(materiais)) != len(materiais):
            raise ValidationError("Material repetido no pedido; some as quantidades em um único item.")
        for item in data.itens:
            material = self.db.query(Material).filter(Material.id == item.material_id).first()
            if not material or not material.ativo:
                raise NotFoundError(f"Material {item.material_id} não encontrado ou inativo.")
            if item.quantidade <= 0 or item.valor_unitario <= 0:
                raise ValidationError("Quantidade e valor unitário devem ser maiores que zero.")

        pedido = PedidoCompra(
            fornecedor_id=data.fornecedor_id,
            obra_id=data.obra_id,
            usuario_id=data.usuario_id,
            status=StatusPedidoCompra.RASCUNHO,
            observacao=data.observacao,
        )
        try:
            self.db.add(pedido)
            self.db.flush()
            for item_data in data.itens:
                self.db.add(ItemPedidoCompra(
                    pedido_id=pedido.id,
                    material_id=item_data.material_id,
                    quantidade=item_data.quantidade,
                    valor_unitario=item_data.valor_unitario,
                    quantidade_recebida=Decimal("0"),
                ))
            registrar_auditoria(
                self.db, entidade="PedidoCompra", entidade_id=pedido.id,
                acao="CRIAR", usuario_id=data.usuario_id,
                dados_depois=snapshot(pedido),
            )
            self.db.commit()
            self.db.refresh(pedido)
            return pedido
        except Exception:
            self.db.rollback()
            logger.exception("Falha ao criar pedido de compra")
            raise

    def update(self, id: int, data: PedidoCompraUpdate) -> PedidoCompra:
        pedido = self.get(id)
        if pedido.status != StatusPedidoCompra.RASCUNHO:
            raise InvalidStatusTransitionError("Somente pedidos em rascunho podem ser editados.")
        updates = data.model_dump(exclude_unset=True)
        if "status" in updates or "usuario_id" in updates:
            raise ValidationError("Status e usuário responsável são controlados pelo fluxo operacional.")
        if "fornecedor_id" in updates:
            fornecedor = self.db.query(Fornecedor).filter(Fornecedor.id == updates["fornecedor_id"]).first()
            if not fornecedor or not fornecedor.ativo:
                raise NotFoundError("Fornecedor não encontrado ou inativo.")
        if "obra_id" in updates:
            obra = self.db.query(Obra).filter(Obra.id == updates["obra_id"]).first()
            if not obra:
                raise NotFoundError("Obra não encontrada.")
        return super().update(id, data)

    def alterar_status(
        self, pedido_id: int, novo_status: StatusPedidoCompra, usuario_id: int | None = None
    ) -> PedidoCompra:
        # Lock + refresh before the status check so a concurrent
        # cancelar/receber cannot both pass on a stale status.
        pedido = self.get_for_update(pedido_id)
        status_anterior = pedido.status
        self.db.expire(pedido, ["itens"])
        if novo_status == StatusPedidoCompra.ENVIADO and pedido.status == StatusPedidoCompra.RASCUNHO:
            pedido.status = StatusPedidoCompra.ENVIADO
        elif novo_status == StatusPedidoCompra.CANCELADO and pedido.status in (
            StatusPedidoCompra.RASCUNHO, StatusPedidoCompra.ENVIADO
        ) and not any(item.quantidade_recebida > 0 for item in pedido.itens):
            pedido.status = StatusPedidoCompra.CANCELADO
        else:
            raise InvalidStatusTransitionError(
                "A transição solicitada não é permitida. Recebimento parcial/total é automático."
            )
        registrar_auditoria(
            self.db, entidade="PedidoCompra", entidade_id=pedido.id,
            acao="ALTERAR_STATUS", usuario_id=usuario_id,
            dados_antes={"status": status_anterior.value},
            dados_depois={"status": pedido.status.value},
        )
        self.db.commit()
        self.db.refresh(pedido)
        logger.info("Pedido %s alterado para %s por usuário %s", pedido_id, novo_status.value, usuario_id)
        return pedido

    def receber_item(
        self, item_id: int, quantidade_recebida: Decimal, usuario_id: int
    ) -> ItemPedidoCompra:
        if quantidade_recebida <= 0:
            raise ValidationError("Quantidade recebida deve ser positiva.")
        item = (
            self.db.query(ItemPedidoCompra)
            .filter(ItemPedidoCompra.id == item_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if not item:
            raise NotFoundError(f"Item {item_id} não encontrado.")
        pedido = (
            self.db.query(PedidoCompra)
            .filter(PedidoCompra.id == item.pedido_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if pedido.status not in (StatusPedidoCompra.ENVIADO, StatusPedidoCompra.RECEBIDO_PARCIAL):
            raise InvalidStatusTransitionError("Somente pedidos enviados ou parcialmente recebidos aceitam recebimento.")
        if pedido.obra_id is None:
            raise ValidationError("Pedido sem obra de destino não pode atualizar estoque.")
        if item.quantidade_recebida + quantidade_recebida > item.quantidade:
            raise ValidationError("Quantidade recebida excede a quantidade pendente do item.")

        movement = MovimentacaoEstoqueCreate(
            obra_id=pedido.obra_id,
            material_id=item.material_id,
            tipo=TipoMovimentacao.ENTRADA,
            quantidade=quantidade_recebida,
            valor_unitario=item.valor_unitario,
            documento=f"PC-{pedido.id}/ITEM-{item.id}",
            observacao=f"Recebimento de pedido de compra #{pedido.id}",
        )
        try:
            # Ledger movement and purchase item share the same database transaction.
            EstoqueService(self.db).movimentar(movement, usuario_id, commit=False)
            item.quantidade_recebida += quantidade_recebida
            self.db.flush()
            # Re-read every item under the pedido lock; the cached
            # collection may predate a concurrent partial receiving.
            itens = (
                self.db.query(ItemPedidoCompra)
                .filter(ItemPedidoCompra.pedido_id == pedido.id)
                .populate_existing()
                .with_for_update()
                .all()
            )
            if all(i.quantidade_recebida >= i.quantidade for i in itens):
                pedido.status = StatusPedidoCompra.RECEBIDO_TOTAL
            else:
                pedido.status = StatusPedidoCompra.RECEBIDO_PARCIAL
            registrar_auditoria(
                self.db, entidade="PedidoCompra", entidade_id=pedido.id,
                acao="RECEBER_ITEM", usuario_id=usuario_id,
                dados_depois={
                    "item_id": item.id,
                    "quantidade_recebida": str(quantidade_recebida),
                    "status": pedido.status.value,
                },
            )
            self.db.commit()
            self.db.refresh(item)
            logger.info(
                "Recebimento item=%s quantidade=%s usuário=%s pedido_status=%s",
                item_id, quantidade_recebida, usuario_id, pedido.status.value,
            )
            return item
        except Exception:
            self.db.rollback()
            logger.exception("Falha transacional no recebimento do pedido %s", pedido.id)
            raise
