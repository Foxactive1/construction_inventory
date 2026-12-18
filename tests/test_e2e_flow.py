"""End-to-end operational flow over real HTTP + JWT + temporary SQLite.

Covers the chain that proves the business rules together: login, obra
creation with team, purchase order, receiving into stock with weighted
average cost, insufficient-balance rejection, material request approval
and fulfillment deducting stock, and per-obra isolation for an outsider.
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
    Perfil,
    UnidadeMedida,
    Usuario,
)
from app.services.usuario import pwd_context

PASSWORD = "senha-de-teste-123"


@pytest.fixture()
def world(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "e2e-test-secret-key-1234567890abcdef")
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

    categoria = CategoriaMaterial(nome="Estrutural")
    unidade = UnidadeMedida(sigla="sc")
    fornecedor = Fornecedor(razao_social="Fornecedor E2E", cnpj="00.000.000/0001-00")
    db.add_all([categoria, unidade, fornecedor])
    db.flush()
    material = Material(
        nome="Cimento", codigo="CIM-E2E",
        categoria_id=categoria.id, unidade_id=unidade.id,
    )
    db.add(material)
    db.commit()
    ids = {
        "users": {nome: user.id for nome, user in users.items()},
        "material_id": material.id,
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
    yield client, ids
    app.dependency_overrides.clear()


def login(client, nome):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": f"{nome}@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def estoque_da_obra(client, headers, obra_id, material_id):
    response = client.get(
        "/api/v1/estoque/por-obra-material/",
        params={"obra_id": obra_id, "material_id": material_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_full_operational_flow(world):
    client, ids = world
    material_id = ids["material_id"]

    # Unauthenticated and wrong-password requests are rejected.
    assert client.get("/api/v1/obras/").status_code == 401
    bad = client.post(
        "/api/v1/auth/login",
        data={"username": "gestor@example.com", "password": "errada"},
    )
    assert bad.status_code == 401

    gestor = login(client, "gestor")
    almoxarife = login(client, "almoxarife")
    solicitante = login(client, "solicitante")
    externo = login(client, "externo")

    # Gestor creates the obra (auto-joined to its team) and adds the team.
    created = client.post(
        "/api/v1/obras/",
        json={"codigo": "OBR-E2E", "nome": "Obra E2E"},
        headers=gestor,
    )
    assert created.status_code == 201, created.text
    obra_id = created.json()["id"]
    for nome in ("almoxarife", "solicitante"):
        added = client.post(
            f"/api/v1/obras/{obra_id}/usuarios",
            json={"usuario_id": ids["users"][nome], "papel": nome},
            headers=gestor,
        )
        assert added.status_code == 201, added.text

    # Outsider (same role, no membership) is isolated from the obra.
    assert client.get(f"/api/v1/obras/{obra_id}", headers=externo).status_code == 403
    assert client.get("/api/v1/estoque/", headers=externo).json() == []

    def criar_e_enviar_pedido(quantidade, valor):
        pedido = client.post(
            "/api/v1/pedidos/",
            json={
                "fornecedor_id": ids["fornecedor_id"],
                "obra_id": obra_id,
                "itens": [{
                    "material_id": material_id,
                    "quantidade": str(quantidade),
                    "valor_unitario": str(valor),
                }],
            },
            headers=almoxarife,
        )
        assert pedido.status_code == 201, pedido.text
        pedido = pedido.json()
        assert pedido["status"] == "rascunho"
        enviado = client.patch(
            f"/api/v1/pedidos/{pedido['id']}/status",
            json={"novo_status": "enviado"},
            headers=gestor,
        )
        assert enviado.status_code == 200, enviado.text
        return pedido

    def receber(pedido, quantidade):
        return client.post(
            f"/api/v1/pedidos/itens/{pedido['itens'][0]['id']}/receber",
            json={"quantidade": str(quantidade)},
            headers=almoxarife,
        )

    # First order fully received: 10 @ 10 -> stock 10, average cost 10.
    pedido1 = criar_e_enviar_pedido(10, 10)
    recebido = receber(pedido1, 10)
    assert recebido.status_code == 200, recebido.text
    assert recebido.json()["status"] == "recebido_total"
    estoque = estoque_da_obra(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("10")
    assert Decimal(str(estoque["custo_medio"])) == Decimal("10")

    # Second order partially received: +5 @ 20 -> 15 units, weighted
    # average (10*10 + 5*20) / 15 = 13.33...
    pedido2 = criar_e_enviar_pedido(10, 20)
    parcial = receber(pedido2, 5)
    assert parcial.status_code == 200, parcial.text
    assert parcial.json()["status"] == "recebido_parcial"
    estoque = estoque_da_obra(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("15")
    assert abs(Decimal(str(estoque["custo_medio"])) - Decimal("13.33")) < Decimal("0.01")

    # Receiving beyond the pending quantity is rejected, stock unchanged.
    excesso = receber(pedido2, 6)
    assert excesso.status_code == 409, excesso.text

    # Stock-out beyond balance is rejected with a clear 400, stock unchanged.
    saida = client.post(
        "/api/v1/movimentacoes/",
        json={
            "obra_id": obra_id, "material_id": material_id,
            "tipo": "saida", "quantidade": "20",
        },
        headers=almoxarife,
    )
    assert saida.status_code == 400, saida.text
    assert "insuficiente" in saida.json()["detail"].lower()
    estoque = estoque_da_obra(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("15")

    # Material request: create -> cannot fulfill before approval ->
    # approve -> fulfill deducts stock through the ledger.
    solicitacao = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": obra_id, "material_id": material_id, "quantidade": "5"},
        headers=solicitante,
    )
    assert solicitacao.status_code == 201, solicitacao.text
    solicitacao = solicitacao.json()
    assert solicitacao["status"] == "pendente"
    assert solicitacao["usuario_id"] == ids["users"]["solicitante"]

    cedo = client.post(
        f"/api/v1/solicitacoes/{solicitacao['id']}/atender", headers=almoxarife
    )
    assert cedo.status_code == 400, cedo.text

    aprovada = client.post(
        f"/api/v1/solicitacoes/{solicitacao['id']}/aprovar", headers=gestor
    )
    assert aprovada.status_code == 200, aprovada.text
    assert aprovada.json()["status"] == "aprovada"

    atendida = client.post(
        f"/api/v1/solicitacoes/{solicitacao['id']}/atender", headers=almoxarife
    )
    assert atendida.status_code == 200, atendida.text
    assert atendida.json()["status"] == "atendida"
    estoque = estoque_da_obra(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("10")

    # A request larger than the balance approves but cannot be fulfilled.
    grande = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": obra_id, "material_id": material_id, "quantidade": "50"},
        headers=solicitante,
    )
    assert grande.status_code == 201, grande.text
    grande_id = grande.json()["id"]
    assert client.post(
        f"/api/v1/solicitacoes/{grande_id}/aprovar", headers=gestor
    ).status_code == 200
    sem_saldo = client.post(
        f"/api/v1/solicitacoes/{grande_id}/atender", headers=almoxarife
    )
    assert sem_saldo.status_code == 400, sem_saldo.text
    estoque = estoque_da_obra(client, almoxarife, obra_id, material_id)
    assert Decimal(str(estoque["quantidade"])) == Decimal("10")
