"""Per-obra isolation: membership/responsavel scope, admin unrestricted."""
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.deps import accessible_obra_ids, has_obra_access, require_obra_access
from app.api.v1.endpoints.estoque import list_estoques
from app.api.v1.endpoints.movimentacoes import create_movimentacao
from app.api.v1.endpoints.obras import list_obras
from app.api.v1.endpoints.pedidos import list_pedidos
from app.models import (
    Base,
    CategoriaMaterial,
    Estoque,
    Fornecedor,
    Material,
    UnidadeMedida,
    Obra,
    ObraUsuario,
    PedidoCompra,
    Perfil,
    Usuario,
)
from app.schemas import MovimentacaoEstoqueCreate


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def scenario(db):
    perfis = {}
    for nome in ("admin", "gestor", "almoxarife", "usuario"):
        perfil = Perfil(nome=nome, permissoes={})
        db.add(perfil)
        perfis[nome] = perfil
    db.flush()

    def make_user(nome, perfil):
        user = Usuario(
            nome=nome,
            email=f"{nome}@example.com",
            senha_hash="x",
            perfil_id=perfis[perfil].id,
            ativo=True,
        )
        db.add(user)
        db.flush()
        return user

    admin = make_user("admin", "admin")
    member = make_user("member", "almoxarife")
    responsavel = make_user("responsavel", "gestor")
    outsider = make_user("outsider", "almoxarife")

    obra_a = Obra(codigo="A", nome="Obra A", responsavel_id=responsavel.id)
    obra_b = Obra(codigo="B", nome="Obra B")
    db.add_all([obra_a, obra_b])
    db.flush()
    db.add(ObraUsuario(obra_id=obra_a.id, usuario_id=member.id, papel="almoxarife"))

    categoria = CategoriaMaterial(nome="Estrutural")
    unidade = UnidadeMedida(sigla="sc")
    fornecedor = Fornecedor(razao_social="Fornecedor", cnpj="00.000.000/0001-00")
    db.add_all([categoria, unidade, fornecedor])
    db.flush()
    material = Material(
        nome="Cimento", codigo="CIM",
        categoria_id=categoria.id, unidade_id=unidade.id,
    )
    db.add(material)
    db.flush()
    db.add_all([
        Estoque(obra_id=obra_a.id, material_id=material.id, quantidade=Decimal("10"), custo_medio=Decimal("5")),
        Estoque(obra_id=obra_b.id, material_id=material.id, quantidade=Decimal("7"), custo_medio=Decimal("5")),
        PedidoCompra(obra_id=obra_b.id, usuario_id=admin.id, fornecedor_id=fornecedor.id),
        PedidoCompra(obra_id=None, usuario_id=member.id, fornecedor_id=fornecedor.id),
    ])
    db.commit()
    return locals()


def test_admin_is_unrestricted(db, scenario):
    assert accessible_obra_ids(db, scenario["admin"]) is None
    assert has_obra_access(db, scenario["admin"], scenario["obra_b"].id)


def test_member_and_responsavel_scope(db, scenario):
    assert accessible_obra_ids(db, scenario["member"]) == {scenario["obra_a"].id}
    assert accessible_obra_ids(db, scenario["responsavel"]) == {scenario["obra_a"].id}
    assert accessible_obra_ids(db, scenario["outsider"]) == set()


def test_require_obra_access_denies_outsider(db, scenario):
    with pytest.raises(HTTPException) as exc:
        require_obra_access(db, scenario["outsider"], scenario["obra_a"].id)
    assert exc.value.status_code == 403


def test_list_obras_and_estoque_are_filtered(db, scenario):
    obras = list_obras(db=db, current_user=scenario["member"])
    assert [o.id for o in obras] == [scenario["obra_a"].id]
    estoques = list_estoques(db=db, current_user=scenario["member"])
    assert {e.obra_id for e in estoques} == {scenario["obra_a"].id}
    assert len(list_obras(db=db, current_user=scenario["admin"])) == 2


def test_list_pedidos_keeps_own_central_order(db, scenario):
    pedidos = list_pedidos(db=db, current_user=scenario["member"])
    # Obra B order is hidden; the member's own central (no-obra) order stays.
    assert len(pedidos) == 1
    assert pedidos[0].obra_id is None


def test_movimentacao_in_foreign_obra_is_denied(db, scenario):
    data = MovimentacaoEstoqueCreate(
        obra_id=scenario["obra_b"].id,
        material_id=scenario["material"].id,
        tipo="entrada",
        quantidade=Decimal("1"),
    )
    with pytest.raises(HTTPException) as exc:
        create_movimentacao(data=data, db=db, current_user=scenario["member"])
    assert exc.value.status_code == 403
