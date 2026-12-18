from app.models.pedido_compra import StatusPedidoCompra
from app.schemas.pedido_compra import ItemPedidoCompraCreate, PedidoCompraCreate


def test_purchase_order_owner_and_status_are_server_defaults():
    payload = PedidoCompraCreate(
        fornecedor_id=1,
        obra_id=1,
        itens=[ItemPedidoCompraCreate(material_id=1, quantidade="2.00", valor_unitario="15.50")],
    )
    assert payload.usuario_id is None
    assert payload.status == StatusPedidoCompra.RASCUNHO
    assert payload.itens[0].quantidade_recebida == 0


def test_purchase_order_accepts_multiple_items():
    payload = PedidoCompraCreate(
        fornecedor_id=1,
        obra_id=1,
        itens=[
            ItemPedidoCompraCreate(material_id=1, quantidade="2", valor_unitario="10"),
            ItemPedidoCompraCreate(material_id=2, quantidade="3", valor_unitario="5"),
        ],
    )
    assert len(payload.itens) == 2
