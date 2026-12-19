"""Regression tests for the critical/high findings of the 2026-12-19 audit.

Covers: movimentacao happy path (was: persisted then HTTP 500), per-obra
isolation on atender solicitacao, repeated status transitions not
duplicating effects (row locks are PostgreSQL-only; SQLite serializes
writes, so here we pin the observable contract), inventario duplicate /
unknown material rejection and approval adjustment computed on the
current balance, fornecedores filtering before pagination, and the
skip/limit contract the frontend pagination loop relies on.
"""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.config import settings
from app.main import app
from app.models import (
    Base,
    CategoriaMaterial,
    Fornecedor,
    Material,
    Obra,
    ObraUsuario,
    Perfil,
    UnidadeMedida,
    Usuario,
)
from app.services.usuario import pwd_context

PASSWORD = "audit-test-password"


@pytest.fixture()
def world(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "audit-test-secret-key-1234567890abcdef")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)

    db = TestingSession()
    perfis = {}
    for nome in ("admin", "gestor", "almoxarife", "usuario"):
        perfil = Perfil(nome=nome, permissoes={})
        db.add(perfil)
        perfis[nome] = perfil
    db.flush()

    users = {}
    for nome, perfil in [
        ("gestor", "gestor"),
        ("almoxarife", "almoxarife"),
        ("solicitante", "usuario"),
        ("externo", "almoxarife"),
    ]:
        user = Usuario(
            nome=nome,
            email=f"{nome}@example.com",
            senha_hash=pwd_context.hash(PASSWORD),
            perfil_id=perfis[perfil].id,
            ativo=True,
        )
        db.add(user)
        users[nome] = user
    db.flush()

    obra_a = Obra(codigo="OBR-A", nome="Obra A", responsavel_id=users["gestor"].id)
    obra_b = Obra(codigo="OBR-B", nome="Obra B")
    db.add_all([obra_a, obra_b])
    db.flush()
    for nome in ("gestor", "almoxarife", "solicitante"):
        db.add(ObraUsuario(obra_id=obra_a.id, usuario_id=users[nome].id, papel=nome))
    # Externo is a legitimate almoxarife -- of the *other* obra.
    db.add(ObraUsuario(obra_id=obra_b.id, usuario_id=users["externo"].id, papel="almoxarife"))

    categoria = CategoriaMaterial(nome="Estrutural")
    unidade = UnidadeMedida(sigla="sc")
    fornecedor = Fornecedor(razao_social="Fornecedor Audit", cnpj="00.000.000/0001-00")
    db.add_all([categoria, unidade, fornecedor])
    db.flush()
    material = Material(
        nome="Cimento", codigo="CIM-AUDIT",
        categoria_id=categoria.id, unidade_id=unidade.id,
    )
    db.add(material)
    db.commit()
    ids = {
        "users": {nome: user.id for nome, user in users.items()},
        "obra_a": obra_a.id,
        "obra_b": obra_b.id,
        "material_id": material.id,
        "categoria_id": categoria.id,
        "unidade_id": unidade.id,
        "fornecedor_id": fornecedor.id,
    }
    db.close()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app, raise_server_exceptions=False)
    yield client, ids, TestingSession
    app.dependency_overrides.clear()


def login(client, nome):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": f"{nome}@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def saldo(client, headers, obra_id, material_id):
    response = client.get(
        "/api/v1/estoque/por-obra-material/",
        params={"obra_id": obra_id, "material_id": material_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def movimentar(client, headers, obra_id, material_id, tipo, quantidade, valor=None):
    payload = {
        "obra_id": obra_id,
        "material_id": material_id,
        "tipo": tipo,
        "quantidade": str(quantidade),
    }
    if valor is not None:
        payload["valor_unitario"] = str(valor)
    return client.post("/api/v1/movimentacoes/", json=payload, headers=headers)


def test_movimentacao_entrada_e_saida_com_sucesso(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")
    obra_id, material_id = ids["obra_a"], ids["material_id"]

    entrada = movimentar(client, almoxarife, obra_id, material_id, "entrada", 10, 5)
    assert entrada.status_code == 201, entrada.text
    body = entrada.json()
    assert body["obra_id"] == obra_id
    assert body["material_id"] == material_id
    assert body["estoque_id"] > 0
    assert body["usuario_id"] == ids["users"]["almoxarife"]
    assert body["tipo"] == "entrada"
    assert Decimal(str(body["quantidade"])) == Decimal("10")

    estoque = saldo(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("10")
    assert Decimal(str(estoque["custo_medio"])) == Decimal("5")

    # Second entry reprices the weighted average: (10*5 + 10*15) / 20 = 10.
    assert movimentar(client, almoxarife, obra_id, material_id, "entrada", 10, 15).status_code == 201
    estoque = saldo(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("20")
    assert Decimal(str(estoque["custo_medio"])) == Decimal("10")

    saida = movimentar(client, almoxarife, obra_id, material_id, "saida", 5)
    assert saida.status_code == 201, saida.text
    assert saida.json()["tipo"] == "saida"
    estoque = saldo(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("15")
    assert Decimal(str(estoque["custo_medio"])) == Decimal("10")


def _solicitacao_aprovada(client, ids, quantidade="4"):
    solicitante = login(client, "solicitante")
    gestor = login(client, "gestor")
    criada = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": quantidade},
        headers=solicitante,
    )
    assert criada.status_code == 201, criada.text
    solicitacao_id = criada.json()["id"]
    aprovada = client.post(f"/api/v1/solicitacoes/{solicitacao_id}/aprovar", headers=gestor)
    assert aprovada.status_code == 200, aprovada.text
    return solicitacao_id


def test_atender_solicitacao_exige_acesso_a_obra(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")
    externo = login(client, "externo")
    assert movimentar(client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10, 5).status_code == 201

    solicitacao_id = _solicitacao_aprovada(client, ids)

    # Almoxarife of another obra must not deduct this obra's stock.
    negado = client.post(f"/api/v1/solicitacoes/{solicitacao_id}/atender", headers=externo)
    assert negado.status_code == 403, negado.text
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("10")

    atendida = client.post(f"/api/v1/solicitacoes/{solicitacao_id}/atender", headers=almoxarife)
    assert atendida.status_code == 200, atendida.text
    assert atendida.json()["status"] == "atendida"
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("6")

    # Repeating the transition errors out without deducting again.
    repetida = client.post(f"/api/v1/solicitacoes/{solicitacao_id}/atender", headers=almoxarife)
    assert repetida.status_code == 400, repetida.text
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("6")


def test_solicitacao_transicoes_repetidas(world):
    client, ids, _ = world
    solicitante = login(client, "solicitante")
    gestor = login(client, "gestor")

    criada = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "1"},
        headers=solicitante,
    )
    solicitacao_id = criada.json()["id"]
    assert client.post(f"/api/v1/solicitacoes/{solicitacao_id}/aprovar", headers=gestor).status_code == 200
    assert client.post(f"/api/v1/solicitacoes/{solicitacao_id}/aprovar", headers=gestor).status_code == 400
    assert client.post(f"/api/v1/solicitacoes/{solicitacao_id}/recusar", headers=gestor).status_code == 400

    outra = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "2"},
        headers=solicitante,
    )
    outra_id = outra.json()["id"]
    assert client.post(f"/api/v1/solicitacoes/{outra_id}/recusar", headers=gestor).status_code == 200
    assert client.post(f"/api/v1/solicitacoes/{outra_id}/recusar", headers=gestor).status_code == 400
    assert client.post(f"/api/v1/solicitacoes/{outra_id}/aprovar", headers=gestor).status_code == 400


def _contagem(client, headers, ids, itens):
    return client.post(
        "/api/v1/inventario/",
        json={"obra_id": ids["obra_a"], "usuario_id": 0, "itens": itens},
        headers=headers,
    )


def _item(material_id, contada):
    return {
        "material_id": material_id,
        "quantidade_sistema": "0",
        "quantidade_contada": str(contada),
        "diferenca": "0",
    }


def test_inventario_rejeita_item_duplicado_e_material_inexistente(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")

    duplicada = _contagem(
        client, almoxarife, ids,
        [_item(ids["material_id"], 8), _item(ids["material_id"], 8)],
    )
    assert duplicada.status_code == 400, duplicada.text
    assert "repetido" in duplicada.json()["detail"].lower()

    inexistente = _contagem(client, almoxarife, ids, [_item(999999, 1)])
    assert inexistente.status_code == 400, inexistente.text
    assert "não encontrado" in inexistente.json()["detail"].lower()

    # Neither attempt persisted a contagem.
    listagem = client.get("/api/v1/inventario/", headers=almoxarife)
    assert listagem.status_code == 200, listagem.text
    assert listagem.json() == []


def test_inventario_aprovacao_ajusta_sobre_saldo_atual(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")
    gestor = login(client, "gestor")
    obra_id, material_id = ids["obra_a"], ids["material_id"]

    assert movimentar(client, almoxarife, obra_id, material_id, "entrada", 10, 5).status_code == 201

    criada = _contagem(client, almoxarife, ids, [_item(material_id, 8)])
    assert criada.status_code == 201, criada.text
    contagem = criada.json()
    # Snapshot at creation: sistema 10, diferenca -2.
    assert Decimal(str(contagem["itens"][0]["quantidade_sistema"])) == Decimal("10")
    assert Decimal(str(contagem["itens"][0]["diferenca"])) == Decimal("-2")
    contagem_id = contagem["id"]

    assert client.post(f"/api/v1/inventario/{contagem_id}/finalizar", headers=gestor).status_code == 200
    assert client.post(f"/api/v1/inventario/{contagem_id}/finalizar", headers=gestor).status_code == 400

    # Stock moves after the count: 10 -> 7. Approving must land on the
    # counted 8 (adjustment +1 over the current balance), not apply the
    # stale snapshot difference (-2 -> 5).
    assert movimentar(client, almoxarife, obra_id, material_id, "saida", 3).status_code == 201
    aprovada = client.post(f"/api/v1/inventario/{contagem_id}/aprovar", headers=gestor)
    assert aprovada.status_code == 200, aprovada.text
    item = aprovada.json()["itens"][0]
    assert Decimal(str(item["quantidade_sistema"])) == Decimal("7")
    assert Decimal(str(item["diferenca"])) == Decimal("1")
    estoque = saldo(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("8")

    # Repeated approval/cancel must not adjust again.
    assert client.post(f"/api/v1/inventario/{contagem_id}/aprovar", headers=gestor).status_code == 400
    assert client.post(f"/api/v1/inventario/{contagem_id}/cancelar", headers=gestor).status_code == 400
    estoque = saldo(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("8")


def test_inventario_cancelar_repetido(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")
    gestor = login(client, "gestor")

    criada = _contagem(client, almoxarife, ids, [_item(ids["material_id"], 0)])
    assert criada.status_code == 201, criada.text
    contagem_id = criada.json()["id"]
    assert client.post(f"/api/v1/inventario/{contagem_id}/cancelar", headers=gestor).status_code == 200
    assert client.post(f"/api/v1/inventario/{contagem_id}/cancelar", headers=gestor).status_code == 400
    assert client.post(f"/api/v1/inventario/{contagem_id}/finalizar", headers=gestor).status_code == 400
    assert client.post(f"/api/v1/inventario/{contagem_id}/aprovar", headers=gestor).status_code == 400


def _pedido_enviado(client, ids, quantidade="4"):
    almoxarife = login(client, "almoxarife")
    gestor = login(client, "gestor")
    criado = client.post(
        "/api/v1/pedidos/",
        json={
            "fornecedor_id": ids["fornecedor_id"],
            "obra_id": ids["obra_a"],
            "itens": [{
                "material_id": ids["material_id"],
                "quantidade": quantidade,
                "valor_unitario": "2",
            }],
        },
        headers=almoxarife,
    )
    assert criado.status_code == 201, criado.text
    pedido = criado.json()
    enviado = client.patch(
        f"/api/v1/pedidos/{pedido['id']}/status",
        json={"novo_status": "enviado"},
        headers=gestor,
    )
    assert enviado.status_code == 200, enviado.text
    return pedido


def test_pedido_transicoes_repetidas_sem_duplicar_estoque(world):
    client, ids, _ = world
    almoxarife = login(client, "almoxarife")
    gestor = login(client, "gestor")

    pedido = _pedido_enviado(client, ids)
    item_id = pedido["itens"][0]["id"]
    recebido = client.post(
        f"/api/v1/pedidos/itens/{item_id}/receber",
        json={"quantidade": "4"},
        headers=almoxarife,
    )
    assert recebido.status_code == 200, recebido.text
    assert recebido.json()["status"] == "recebido_total"
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("4")

    # Receiving again / cancelling a received order: error, no new stock.
    assert client.post(
        f"/api/v1/pedidos/itens/{item_id}/receber",
        json={"quantidade": "1"},
        headers=almoxarife,
    ).status_code == 409
    assert client.patch(
        f"/api/v1/pedidos/{pedido['id']}/status",
        json={"novo_status": "cancelado"},
        headers=gestor,
    ).status_code == 409
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("4")

    # Cancelled order cannot be cancelled again nor received.
    outro = _pedido_enviado(client, ids)
    assert client.patch(
        f"/api/v1/pedidos/{outro['id']}/status",
        json={"novo_status": "cancelado"},
        headers=gestor,
    ).status_code == 200
    assert client.patch(
        f"/api/v1/pedidos/{outro['id']}/status",
        json={"novo_status": "cancelado"},
        headers=gestor,
    ).status_code == 409
    assert client.post(
        f"/api/v1/pedidos/itens/{outro['itens'][0]['id']}/receber",
        json={"quantidade": "1"},
        headers=almoxarife,
    ).status_code == 409
    estoque = saldo(client, almoxarife, ids["obra_a"], ids["material_id"])
    assert Decimal(str(estoque["quantidade"])) == Decimal("4")


def test_fornecedores_filtra_antes_de_paginar(world):
    client, ids, TestingSession = world
    gestor = login(client, "gestor")
    db = TestingSession()
    db.add_all([
        Fornecedor(razao_social="Ativo 1", cnpj="11.111.111/0001-11", ativo=True),
        Fornecedor(razao_social="Ativo 2", cnpj="22.222.222/0001-22", ativo=True),
        # Newest row is inactive: filtering after limit would shrink page 1.
        Fornecedor(razao_social="Inativo", cnpj="33.333.333/0001-33", ativo=False),
    ])
    db.commit()
    db.close()

    pagina1 = client.get("/api/v1/fornecedores/", params={"skip": 0, "limit": 2}, headers=gestor)
    assert pagina1.status_code == 200, pagina1.text
    assert len(pagina1.json()) == 2
    pagina2 = client.get("/api/v1/fornecedores/", params={"skip": 2, "limit": 2}, headers=gestor)
    assert len(pagina2.json()) == 1
    nomes = {f["razao_social"] for f in pagina1.json() + pagina2.json()}
    assert nomes == {"Fornecedor Audit", "Ativo 1", "Ativo 2"}


def test_paginacao_skip_limit_cobre_mais_de_100(world):
    """Contract the frontend requestAll loop relies on: disjoint pages."""
    client, ids, TestingSession = world
    gestor = login(client, "gestor")
    db = TestingSession()
    db.add_all([
        Material(
            nome=f"Material {i}", codigo=f"MAT-{i:03d}",
            categoria_id=ids["categoria_id"], unidade_id=ids["unidade_id"],
        )
        for i in range(105)
    ])
    db.commit()
    db.close()

    vistos = []
    skip = 0
    while True:
        pagina = client.get(
            "/api/v1/materiais/", params={"skip": skip, "limit": 100}, headers=gestor
        )
        assert pagina.status_code == 200, pagina.text
        lote = pagina.json()
        vistos.extend(m["id"] for m in lote)
        if len(lote) < 100:
            break
        skip += 100
    assert len(vistos) == 106  # 105 created + fixture material
    assert len(set(vistos)) == 106
