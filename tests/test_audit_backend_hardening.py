"""Regression tests for audit pacote 3 (backend hardening).

One test (or group) per scope item: config fail-closed, login
rate-limit, docs/headers, RBAC central + leitura mascarada, gestor
da obra, anti-lockout, obra atômica, PUT solicitação, criador de
pedido, race/custo médio, Decimal/bloqueios, DELETE coerentes,
clamp de paginação, migration 0002, validação de schema,
requirements/render, contagem/transferência e PBKDF2/sessionmaker.
"""
import os
import sqlite3
import subprocess
import sys
import threading
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core import rate_limit
from app.core.config import Settings, settings
from app.core.database import SessionLocal, _enable_sqlite_foreign_keys
from app.main import app, create_app
from app.models import (
    Base,
    CategoriaMaterial,
    Estoque,
    Fornecedor,
    Material,
    Obra,
    ObraUsuario,
    PedidoCompra,
    Perfil,
    UnidadeMedida,
    Usuario,
)
from app.schemas import MovimentacaoEstoqueCreate
from app.services.estoque import EstoqueService
from app.services.exceptions import ValidationError
from app.services.usuario import PBKDF2_ROUNDS, UsuarioService, pwd_context

PASSWORD = "SenhaForte123!hardening"
HASH = pwd_context.hash(PASSWORD)
REPO = Path(__file__).resolve().parent.parent


@pytest.fixture()
def world(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "hardening-test-secret-key-1234567890")
    rate_limit.clear_all()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)
    db = TestingSession()
    perfis = {}
    for nome in ("admin", "administrador", "gestor", "almoxarife", "usuario", "visitante"):
        perfil = Perfil(nome=nome, permissoes={})
        db.add(perfil)
        perfis[nome] = perfil
    db.flush()

    def make_user(nome, perfil, ativo=True):
        user = Usuario(
            nome=nome, email=f"{nome}@example.com", senha_hash=HASH,
            perfil_id=perfis[perfil].id, ativo=ativo,
        )
        db.add(user)
        db.flush()
        return user

    users = {
        "admin": make_user("admin", "admin"),
        "admin2": make_user("admin2", "administrador"),
        "gestor": make_user("gestor", "gestor"),
        "gerente_membro": make_user("gerente_membro", "gestor"),
        "almoxarife": make_user("almoxarife", "almoxarife"),
        "almox_visitante": make_user("almox_visitante", "almoxarife"),
        "solicitante": make_user("solicitante", "usuario"),
        "visitante": make_user("visitante", "visitante"),
        "externo": make_user("externo", "gestor"),
        "inativo": make_user("inativo", "usuario", ativo=False),
    }
    obra_a = Obra(codigo="OBR-A", nome="Obra A", responsavel_id=users["gestor"].id)
    obra_b = Obra(codigo="OBR-B", nome="Obra B", responsavel_id=users["externo"].id)
    db.add_all([obra_a, obra_b])
    db.flush()
    memberships = [
        ("gestor", obra_a, "gestor"),
        ("gerente_membro", obra_a, "colaborador"),
        ("almoxarife", obra_a, "almoxarife"),
        ("almoxarife", obra_b, "almoxarife"),
        ("almox_visitante", obra_a, "visitante"),
        ("solicitante", obra_a, "solicitante"),
        ("visitante", obra_a, "visitante"),
        ("externo", obra_b, "gestor"),
    ]
    for nome, obra, papel in memberships:
        db.add(ObraUsuario(obra_id=obra.id, usuario_id=users[nome].id, papel=papel))
    categoria = CategoriaMaterial(nome="Estrutural")
    unidade = UnidadeMedida(sigla="sc")
    fornecedor = Fornecedor(
        razao_social="Fornecedor Hardening", cnpj="00.000.000/0001-00",
        email="contato@fornecedor.example.com", telefone="11999990000",
    )
    db.add_all([categoria, unidade, fornecedor])
    db.flush()
    material = Material(
        nome="Cimento", codigo="CIM-HARD",
        categoria_id=categoria.id, unidade_id=unidade.id,
    )
    db.add(material)
    db.commit()
    ids = {
        "users": {nome: user.id for nome, user in users.items()},
        "perfis": {nome: perfil.id for nome, perfil in perfis.items()},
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
    headers_cache = {}

    def login(nome):
        if nome not in headers_cache:
            response = client.post(
                "/api/v1/auth/login",
                data={"username": f"{nome}@example.com", "password": PASSWORD},
            )
            assert response.status_code == 200, response.text
            headers_cache[nome] = {
                "Authorization": f"Bearer {response.json()['access_token']}"
            }
        return headers_cache[nome]

    yield client, ids, TestingSession, login
    app.dependency_overrides.clear()
    rate_limit.clear_all()


def movimentar(client, headers, obra_id, material_id, tipo, quantidade, valor=None, **extra):
    payload = {
        "obra_id": obra_id, "material_id": material_id,
        "tipo": tipo, "quantidade": str(quantidade), **extra,
    }
    if valor is not None:
        payload["valor_unitario"] = str(valor)
    return client.post("/api/v1/movimentacoes/", json=payload, headers=headers)


def saldo(client, headers, obra_id, material_id):
    response = client.get(
        "/api/v1/estoque/por-obra-material/",
        params={"obra_id": obra_id, "material_id": material_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


# --- 1. Config fail-closed -------------------------------------------------

def _settings(monkeypatch, **env):
    for key in ("ENVIRONMENT", "DATABASE_URL", "SECRET_KEY", "ALGORITHM",
                "ACCESS_TOKEN_EXPIRE_MINUTES", "CORS_ORIGINS"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings()


def test_config_environment_invalido_falha(monkeypatch):
    config = _settings(monkeypatch, ENVIRONMENT="producao")
    with pytest.raises(RuntimeError, match="ENVIRONMENT inválido"):
        config.validate()


def test_config_producao_fail_closed(monkeypatch):
    base = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "x" * 40,
        "DATABASE_URL": "postgresql://user:pass@host/db",
        "CORS_ORIGINS": "https://frontend.example.com",
    }
    _settings(monkeypatch, **base).validate()  # válido não levanta

    sem_banco = {k: v for k, v in base.items() if k != "DATABASE_URL"}
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        _settings(monkeypatch, **sem_banco).validate()
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        _settings(monkeypatch, **{**base, "DATABASE_URL": "sqlite:///./x.db"}).validate()
    with pytest.raises(RuntimeError, match=r"CORS_ORIGINS=\*"):
        _settings(monkeypatch, **{**base, "CORS_ORIGINS": "*"}).validate()
    with pytest.raises(RuntimeError, match="ALGORITHM"):
        _settings(monkeypatch, **{**base, "ALGORITHM": "none"}).validate()
    with pytest.raises(RuntimeError, match="ACCESS_TOKEN"):
        _settings(monkeypatch, **{**base, "ACCESS_TOKEN_EXPIRE_MINUTES": "99999"}).validate()
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        _settings(monkeypatch, **{**base, "SECRET_KEY": "curta"}).validate()


def test_config_sem_environment_com_postgres_remoto_falha(monkeypatch):
    config = _settings(
        monkeypatch, DATABASE_URL="postgresql://user:pass@db.example.com/app"
    )
    with pytest.raises(RuntimeError, match="ENVIRONMENT não definido"):
        config.validate()
    # Postgres local de desenvolvimento continua permitido.
    _settings(
        monkeypatch, DATABASE_URL="postgresql://user:pass@localhost/app"
    ).validate()


def test_config_dev_defaults_explicitos(monkeypatch):
    config = _settings(monkeypatch)
    assert config.ENVIRONMENT == "development"
    assert config.DATABASE_URL.startswith("sqlite")
    config.validate()


# --- 2. Login rate-limit ----------------------------------------------------

def test_login_rate_limit_429(world, monkeypatch):
    client, _ids, _factory, _login = world
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILURES", 3)
    for _ in range(3):
        response = client.post(
            "/api/v1/auth/login",
            data={"username": "admin@example.com", "password": "errada"},
        )
        assert response.status_code == 401
    blocked = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": PASSWORD},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    # Outro email no mesmo IP não é afetado.
    other = client.post(
        "/api/v1/auth/login",
        data={"username": "gestor@example.com", "password": PASSWORD},
    )
    assert other.status_code == 200


def test_login_sucesso_limpa_falhas(world, monkeypatch):
    client, _ids, _factory, _login = world
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILURES", 3)
    for _ in range(2):
        assert client.post(
            "/api/v1/auth/login",
            data={"username": "admin@example.com", "password": "errada"},
        ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        data={"username": "ADMIN@example.com", "password": PASSWORD},
    ).status_code == 200  # email case-insensitive
    for _ in range(2):
        assert client.post(
            "/api/v1/auth/login",
            data={"username": "admin@example.com", "password": "errada"},
        ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": PASSWORD},
    ).status_code == 200


# --- 3. Docs/headers --------------------------------------------------------

def test_docs_desligados_e_headers_em_producao():
    fake = SimpleNamespace(
        is_production=True, CORS_ORIGINS=["https://frontend.example.com"]
    )
    client = TestClient(create_app(fake), raise_server_exceptions=False)
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    health = client.get("/health")
    assert health.headers["Strict-Transport-Security"].startswith("max-age=")
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in health.headers["Content-Security-Policy"]
    assert health.headers["Referrer-Policy"] == "no-referrer"


def test_headers_em_dev_sem_hsts():
    client = TestClient(app, raise_server_exceptions=False)
    health = client.get("/health")
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert "Strict-Transport-Security" not in health.headers
    assert client.get("/docs").status_code == 200


# --- 4. RBAC central + leitura mascarada ------------------------------------

def test_administrador_equivale_admin_na_aprovacao(world):
    client, ids, _factory, login = world
    solicitante, admin2 = login("solicitante"), login("admin2")
    criada = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "1"},
        headers=solicitante,
    )
    assert criada.status_code == 201, criada.text
    aprovada = client.post(
        f"/api/v1/solicitacoes/{criada.json()['id']}/aprovar", headers=admin2
    )
    assert aprovada.status_code == 200, aprovada.text


def test_leitura_mascarada_por_nivel(world):
    client, ids, _factory, login = world
    almoxarife, solicitante, visitante = login("almoxarife"), login("solicitante"), login("visitante")
    assert movimentar(client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10, 5).status_code == 201

    materiais_visitante = client.get("/api/v1/materiais/", headers=visitante).json()
    assert materiais_visitante[0]["custo_medio"] is None
    materiais_almox = client.get("/api/v1/materiais/", headers=almoxarife).json()
    assert Decimal(str(materiais_almox[0]["custo_medio"])) == Decimal("5.00")

    assert client.get("/api/v1/estoque/", headers=visitante).status_code == 403
    assert client.get("/api/v1/fornecedores/", headers=visitante).status_code == 403
    estoque_solicitante = client.get("/api/v1/estoque/", headers=solicitante).json()
    assert estoque_solicitante and estoque_solicitante[0]["custo_medio"] is None
    fornecedores_solicitante = client.get("/api/v1/fornecedores/", headers=solicitante).json()
    assert fornecedores_solicitante[0]["email"] is None
    assert fornecedores_solicitante[0]["telefone"] is None
    fornecedores_almox = client.get("/api/v1/fornecedores/", headers=almoxarife).json()
    assert fornecedores_almox[0]["email"] == "contato@fornecedor.example.com"

    equipe_visitante = client.get(f"/api/v1/obras/{ids['obra_a']}/usuarios", headers=visitante).json()
    assert all(m["usuario_email"] == "" for m in equipe_visitante)
    equipe_almox = client.get(f"/api/v1/obras/{ids['obra_a']}/usuarios", headers=almoxarife).json()
    assert all(m["usuario_email"] for m in equipe_almox)


def test_papel_visitante_limita_almoxarife(world):
    client, ids, _factory, login = world
    almox_visitante = login("almox_visitante")
    assert client.get("/api/v1/estoque/", headers=almox_visitante).json() == []
    resposta = movimentar(
        client, almox_visitante, ids["obra_a"], ids["material_id"], "entrada", 1, 5
    )
    assert resposta.status_code == 403


# --- 5. Gestor da obra -------------------------------------------------------

def test_equipe_so_gestor_da_obra(world):
    client, ids, _factory, login = world
    gerente_membro, gestor = login("gerente_membro"), login("gestor")
    alvo = ids["users"]["inativo"]
    # Gerente de perfil, mas só colaborador nesta obra: não gerencia.
    assert client.post(
        f"/api/v1/obras/{ids['obra_a']}/usuarios",
        json={"usuario_id": ids["users"]["visitante"], "papel": "colaborador"},
        headers=gerente_membro,
    ).status_code in (403, 409)
    # Novo membro ativo adicionado pelo gestor da obra.
    admin = login("admin")
    novo = client.post(
        "/api/v1/usuarios/",
        json={
            "nome": "Novo", "email": "NOVO@example.com",
            "perfil_id": ids["perfis"]["usuario"], "senha": "SenhaNova123!x",
        },
        headers=admin,
    )
    assert novo.status_code == 201, novo.text
    assert novo.json()["email"] == "novo@example.com"
    assert client.post(
        f"/api/v1/obras/{ids['obra_a']}/usuarios",
        json={"usuario_id": novo.json()["id"], "papel": "colaborador"},
        headers=gerente_membro,
    ).status_code == 403
    assert client.post(
        f"/api/v1/obras/{ids['obra_a']}/usuarios",
        json={"usuario_id": novo.json()["id"], "papel": "colaborador"},
        headers=gestor,
    ).status_code == 201
    assert client.delete(
        f"/api/v1/obras/{ids['obra_a']}/usuarios/{novo.json()['id']}",
        headers=gerente_membro,
    ).status_code == 403
    # Trocar responsável: gerente_membro não, gestor sim; inativo nunca.
    assert client.put(
        f"/api/v1/obras/{ids['obra_a']}",
        json={"responsavel_id": ids["users"]["almoxarife"]},
        headers=gerente_membro,
    ).status_code == 403
    assert client.put(
        f"/api/v1/obras/{ids['obra_a']}",
        json={"responsavel_id": alvo},
        headers=gestor,
    ).status_code == 404
    assert client.put(
        f"/api/v1/obras/{ids['obra_a']}",
        json={"responsavel_id": ids["users"]["almoxarife"]},
        headers=gestor,
    ).status_code == 200


# --- 6. Anti-lockout ---------------------------------------------------------

def test_admin_nao_se_inativa_nem_rebaixa(world):
    client, ids, _factory, login = world
    admin = login("admin")
    meu_id = ids["users"]["admin"]
    assert client.put(
        f"/api/v1/usuarios/{meu_id}", json={"ativo": False}, headers=admin
    ).status_code == 409
    assert client.put(
        f"/api/v1/usuarios/{meu_id}",
        json={"perfil_id": ids["perfis"]["usuario"]}, headers=admin,
    ).status_code == 409
    assert client.delete(f"/api/v1/usuarios/{meu_id}", headers=admin).status_code == 409


def test_ultimo_admin_protegido(world):
    _client, ids, factory, _login = world
    db = factory()
    service = UsuarioService(db)
    # Inativa o segundo admin; o restante vira o último ativo.
    from app.schemas import UsuarioUpdate

    service.update(ids["users"]["admin2"], UsuarioUpdate(ativo=False))
    with pytest.raises(ValidationError, match="último administrador"):
        service.delete(ids["users"]["admin"])
    with pytest.raises(ValidationError, match="último administrador"):
        service.update(
            ids["users"]["admin"],
            UsuarioUpdate(perfil_id=ids["perfis"]["usuario"]),
        )
    db.close()


# --- 7. Obra atômica ---------------------------------------------------------

def test_criacao_obra_atomica(world):
    client, ids, _factory, login = world
    gestor = login("gestor")
    falha = client.post(
        "/api/v1/obras/",
        json={
            "codigo": "OBR-ATOMICA", "nome": "Atômica",
            "responsavel_id": ids["users"]["inativo"],
        },
        headers=gestor,
    )
    assert falha.status_code == 400
    # Nada ficou órfão: o mesmo código pode ser usado em seguida.
    criada = client.post(
        "/api/v1/obras/",
        json={"codigo": "OBR-ATOMICA", "nome": "Atômica"},
        headers=gestor,
    )
    assert criada.status_code == 201, criada.text
    equipe = client.get(
        f"/api/v1/obras/{criada.json()['id']}/usuarios", headers=gestor
    ).json()
    assert [(m["usuario_id"], m["papel"]) for m in equipe] == [
        (ids["users"]["gestor"], "gestor")
    ]


# --- 8. PUT solicitação ------------------------------------------------------

def test_put_solicitacao_nao_fura_fluxo(world):
    client, ids, _factory, login = world
    solicitante, gestor, admin = login("solicitante"), login("gestor"), login("admin")
    criada = client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "2"},
        headers=solicitante,
    ).json()
    for payload in ({"status": "atendida"}, {"aprovado_por": ids["users"]["admin"]},
                    {"obra_id": ids["obra_b"]}):
        assert client.put(
            f"/api/v1/solicitacoes/{criada['id']}", json=payload, headers=admin
        ).status_code == 422
    editada = client.put(
        f"/api/v1/solicitacoes/{criada['id']}",
        json={"quantidade": "3", "justificativa": "ajuste"}, headers=solicitante,
    )
    assert editada.status_code == 200, editada.text
    assert Decimal(str(editada.json()["quantidade"])) == Decimal("3")
    assert client.post(
        f"/api/v1/solicitacoes/{criada['id']}/aprovar", headers=gestor
    ).status_code == 200
    assert client.put(
        f"/api/v1/solicitacoes/{criada['id']}",
        json={"quantidade": "4"}, headers=admin,
    ).status_code == 409


# --- 9. Criador de pedido ----------------------------------------------------

def test_criador_perde_acesso_ao_sair_da_obra(world):
    client, ids, factory, login = world
    almoxarife, gestor = login("almoxarife"), login("gestor")
    pedido = client.post(
        "/api/v1/pedidos/",
        json={
            "fornecedor_id": ids["fornecedor_id"], "obra_id": ids["obra_a"],
            "itens": [{"material_id": ids["material_id"], "quantidade": "1",
                       "valor_unitario": "5"}],
        },
        headers=almoxarife,
    )
    assert pedido.status_code == 201, pedido.text
    pedido_id = pedido.json()["id"]
    assert client.get(f"/api/v1/pedidos/{pedido_id}", headers=almoxarife).status_code == 200
    assert client.delete(
        f"/api/v1/obras/{ids['obra_a']}/usuarios/{ids['users']['almoxarife']}",
        headers=gestor,
    ).status_code == 204
    assert client.get(f"/api/v1/pedidos/{pedido_id}", headers=almoxarife).status_code == 403
    assert all(
        p["id"] != pedido_id
        for p in client.get("/api/v1/pedidos/", headers=almoxarife).json()
    )
    # Pedido central (sem obra) continua do criador.
    db = factory()
    central = PedidoCompra(
        fornecedor_id=ids["fornecedor_id"], obra_id=None,
        usuario_id=ids["users"]["almoxarife"],
    )
    db.add(central)
    db.commit()
    central_id = central.id
    db.close()
    assert client.get(f"/api/v1/pedidos/{central_id}", headers=almoxarife).status_code == 200
    assert client.get(f"/api/v1/pedidos/{central_id}", headers=gestor).status_code == 403


# --- 10. Custo médio / race --------------------------------------------------

def test_entrada_exige_valor_e_sincroniza_custo_material(world):
    client, ids, _factory, login = world
    almoxarife = login("almoxarife")
    sem_valor = movimentar(client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10)
    assert sem_valor.status_code == 400
    assert "valor_unitario" in sem_valor.json()["detail"]
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10, 0
    ).status_code == 422
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10, 5
    ).status_code == 201
    assert movimentar(
        client, almoxarife, ids["obra_b"], ids["material_id"], "entrada", 10, 15
    ).status_code == 201
    material = client.get(f"/api/v1/materiais/{ids['material_id']}", headers=almoxarife).json()
    assert Decimal(str(material["custo_medio"])) == Decimal("10.00")
    # PUT custo_medio é derivado: aceito, mas não aplicado.
    atualizado = client.put(
        f"/api/v1/materiais/{ids['material_id']}",
        json={"custo_medio": "999"}, headers=almoxarife,
    )
    assert atualizado.status_code == 200
    assert Decimal(str(atualizado.json()["custo_medio"])) == Decimal("10.00")


def test_material_minimo_maior_que_maximo_rejeitado(world):
    client, ids, _factory, login = world
    almoxarife = login("almoxarife")
    assert client.post(
        "/api/v1/materiais/",
        json={
            "codigo": "MAT-MINMAX", "nome": "MinMax",
            "categoria_id": ids["categoria_id"], "unidade_id": ids["unidade_id"],
            "estoque_minimo": "10", "estoque_maximo": "5",
        },
        headers=almoxarife,
    ).status_code == 422
    # Update parcial cruzando com o valor gravado também é rejeitado.
    assert client.put(
        f"/api/v1/materiais/{ids['material_id']}",
        json={"estoque_maximo": "5"}, headers=almoxarife,
    ).status_code == 200
    assert client.put(
        f"/api/v1/materiais/{ids['material_id']}",
        json={"estoque_minimo": "9"}, headers=almoxarife,
    ).status_code == 422


def test_race_primeira_entrada(tmp_path):
    db_path = tmp_path / "race.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False, "timeout": 30}
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    db = factory()
    perfil = Perfil(nome="almoxarife", permissoes={})
    db.add(perfil)
    db.flush()
    user = Usuario(nome="u", email="u@example.com", senha_hash=HASH, perfil_id=perfil.id)
    obra = Obra(codigo="OBR-RACE", nome="Race")
    categoria = CategoriaMaterial(nome="Cat")
    unidade = UnidadeMedida(sigla="un")
    db.add_all([user, obra, categoria, unidade])
    db.flush()
    material = Material(
        nome="Mat", codigo="MAT-RACE", categoria_id=categoria.id, unidade_id=unidade.id
    )
    db.add(material)
    db.commit()
    obra_id, material_id, user_id = obra.id, material.id, user.id
    db.close()

    barrier = threading.Barrier(2)
    erros = []

    def entrada():
        session = factory()
        try:
            barrier.wait(timeout=10)
            EstoqueService(session).movimentar(
                MovimentacaoEstoqueCreate(
                    obra_id=obra_id, material_id=material_id, tipo="entrada",
                    quantidade=Decimal("10"), valor_unitario=Decimal("5"),
                ),
                user_id,
            )
        except Exception as exc:  # noqa: BLE001 - coletado para assert
            erros.append(exc)
        finally:
            session.close()

    threads = [threading.Thread(target=entrada) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert erros == []
    db = factory()
    estoque = db.query(Estoque).one()
    assert estoque.quantidade == Decimal("20.00")
    assert len(estoque.movimentacoes) == 2
    db.close()


# --- 11. Decimal / bloqueios -------------------------------------------------

def test_decimal_escala_e_teto(world):
    client, ids, _factory, login = world
    almoxarife = login("almoxarife")
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", "0.001", 5
    ).status_code == 422
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada",
        "99999999999.99", 5,
    ).status_code == 422
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", "1.10", "2.345"
    ).status_code == 422


def test_material_inativo_e_obra_paralisada_bloqueiam(world):
    client, ids, _factory, login = world
    almoxarife, gestor, solicitante = login("almoxarife"), login("gestor"), login("solicitante")
    assert client.put(
        f"/api/v1/materiais/{ids['material_id']}", json={"ativo": False},
        headers=almoxarife,
    ).status_code == 200
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 1, 5
    ).status_code == 400
    assert client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "1"},
        headers=solicitante,
    ).status_code == 409
    assert client.post(
        "/api/v1/inventario/",
        json={"obra_id": ids["obra_a"], "itens": [
            {"material_id": ids["material_id"], "quantidade_contada": "0"}]},
        headers=almoxarife,
    ).status_code == 400
    assert client.put(
        f"/api/v1/materiais/{ids['material_id']}", json={"ativo": True},
        headers=almoxarife,
    ).status_code == 200
    assert client.put(
        f"/api/v1/obras/{ids['obra_a']}", json={"status": "paralisada"}, headers=gestor
    ).status_code == 200
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 1, 5
    ).status_code == 400
    assert client.post(
        "/api/v1/solicitacoes/",
        json={"obra_id": ids["obra_a"], "material_id": ids["material_id"], "quantidade": "1"},
        headers=solicitante,
    ).status_code == 409
    assert client.post(
        "/api/v1/inventario/",
        json={"obra_id": ids["obra_a"], "itens": [
            {"material_id": ids["material_id"], "quantidade_contada": "0"}]},
        headers=almoxarife,
    ).status_code == 400


# --- 12. DELETE coerentes ----------------------------------------------------

def test_delete_categoria_soft_e_material_bloqueia_inativa(world):
    client, ids, _factory, login = world
    almoxarife = login("almoxarife")
    assert client.delete(
        f"/api/v1/materiais/categorias/{ids['categoria_id']}", headers=almoxarife
    ).status_code == 204
    ativas = client.get("/api/v1/materiais/categorias", headers=almoxarife).json()
    assert all(c["id"] != ids["categoria_id"] for c in ativas)
    todas = client.get(
        "/api/v1/materiais/categorias", params={"ativos": False}, headers=almoxarife
    ).json()
    assert [c for c in todas if c["id"] == ids["categoria_id"]][0]["ativo"] is False
    assert client.post(
        "/api/v1/materiais/",
        json={
            "codigo": "MAT-CAT-INATIVA", "nome": "X",
            "categoria_id": ids["categoria_id"], "unidade_id": ids["unidade_id"],
        },
        headers=almoxarife,
    ).status_code == 400


def test_delete_perfil_e_obra_coerentes(world):
    client, ids, _factory, login = world
    admin, gestor, almoxarife = login("admin"), login("gestor"), login("almoxarife")
    # Perfil em uso e perfil admin: 409 explícito.
    assert client.delete(
        f"/api/v1/perfis/{ids['perfis']['usuario']}", headers=admin
    ).status_code == 409
    assert client.delete(
        f"/api/v1/perfis/{ids['perfis']['admin']}", headers=admin
    ).status_code == 409
    novo_perfil = client.post(
        "/api/v1/perfis/", json={"nome": "temporario"}, headers=admin
    ).json()
    assert client.delete(
        f"/api/v1/perfis/{novo_perfil['id']}", headers=admin
    ).status_code == 204
    # Obra vazia exclui; obra com estoque responde o motivo real.
    vazia = client.post(
        "/api/v1/obras/", json={"codigo": "OBR-VAZIA", "nome": "Vazia"}, headers=gestor
    ).json()
    assert client.delete(f"/api/v1/obras/{vazia['id']}", headers=gestor).status_code == 204
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 1, 5
    ).status_code == 201
    conflito = client.delete(f"/api/v1/obras/{ids['obra_a']}", headers=gestor)
    assert conflito.status_code == 409
    assert "estoques" in conflito.json()["detail"]


# --- 13. Clamp de paginação --------------------------------------------------

def test_paginacao_clamp(world):
    client, _ids, _factory, login = world
    almoxarife = login("almoxarife")
    for params in ({"limit": 0}, {"limit": -5}, {"skip": -1}, {"limit": 99999}):
        response = client.get("/api/v1/materiais/", params=params, headers=almoxarife)
        assert response.status_code == 200, (params, response.text)
    assert len(client.get(
        "/api/v1/materiais/", params={"limit": 0}, headers=almoxarife
    ).json()) == 1


# --- 15. Validação de schema -------------------------------------------------

def test_validacao_schema_strict(world):
    client, ids, _factory, login = world
    admin, almoxarife = login("admin"), login("almoxarife")
    # extra=forbid
    assert client.post(
        "/api/v1/materiais/categorias",
        json={"nome": "Nova", "campo_extra": 1}, headers=almoxarife,
    ).status_code == 422
    # ids gt=0 e strings só com espaços
    assert client.post(
        "/api/v1/materiais/",
        json={"codigo": "X", "nome": "X", "categoria_id": 0,
              "unidade_id": ids["unidade_id"]},
        headers=almoxarife,
    ).status_code == 422
    assert client.post(
        "/api/v1/materiais/categorias", json={"nome": "   "}, headers=almoxarife
    ).status_code == 422
    # null explícito em update não-nulável
    assert client.put(
        f"/api/v1/materiais/{ids['material_id']}", json={"nome": None},
        headers=almoxarife,
    ).status_code == 422
    # Fornecedor.email EmailStr + lower
    assert client.post(
        "/api/v1/fornecedores/",
        json={"razao_social": "F", "cnpj": "11.222.333/0001-81", "email": "invalido"},
        headers=almoxarife,
    ).status_code == 422
    fornecedor = client.post(
        "/api/v1/fornecedores/",
        json={"razao_social": "F", "cnpj": "11.222.333/0001-81",
              "email": "CONTATO@F.example.com"},
        headers=almoxarife,
    )
    assert fornecedor.status_code == 201, fornecedor.text
    assert fornecedor.json()["email"] == "contato@f.example.com"
    # Senha curta: 422 sem ecoar a senha enviada.
    resposta = client.post(
        "/api/v1/usuarios/",
        json={"nome": "Fraco", "email": "fraco@example.com",
              "perfil_id": ids["perfis"]["usuario"], "senha": "curta!A1"},
        headers=admin,
    )
    assert resposta.status_code == 422
    assert "curta!A1" not in resposta.text


# --- 16. Requirements / render ----------------------------------------------

def test_requirements_e_render():
    prod = (REPO / "requirements.txt").read_text()
    assert "pytest" not in prod and "httpx" not in prod
    assert "pydantic-settings" not in prod and "bcrypt" not in prod
    for linha in prod.splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#"):
            assert "==" in linha, linha
    dev = (REPO / "requirements-dev.txt").read_text()
    assert "pytest==" in dev and "httpx==" in dev
    render = (REPO / "render.yaml").read_text()
    assert "https://construction-inventory-ztq5.onrender.com" in render
    assert "construction-inventory.vercel.app" not in render
    assert "CORS_ORIGINS\n        sync: false" in render
    assert "SEED_ADMIN_ON_STARTUP" in render  # ciclo bootstrap mantido


# --- 17. Contagem / transferência -------------------------------------------

def test_put_contagem_so_aberta(world):
    client, ids, _factory, login = world
    almoxarife, gestor = login("almoxarife"), login("gestor")
    criada = client.post(
        "/api/v1/inventario/",
        json={"obra_id": ids["obra_a"], "itens": [
            {"material_id": ids["material_id"], "quantidade_contada": "0"}]},
        headers=almoxarife,
    )
    assert criada.status_code == 201, criada.text
    contagem_id = criada.json()["id"]
    assert client.put(
        f"/api/v1/inventario/{contagem_id}",
        json={"observacao": "recontar"}, headers=almoxarife,
    ).status_code == 200
    assert client.post(
        f"/api/v1/inventario/{contagem_id}/finalizar", headers=gestor
    ).status_code == 200
    assert client.put(
        f"/api/v1/inventario/{contagem_id}",
        json={"observacao": "tarde demais"}, headers=almoxarife,
    ).status_code == 409
    assert client.delete(
        f"/api/v1/inventario/{contagem_id}", headers=almoxarife
    ).status_code == 204  # DELETE = cancelar (ainda não aprovada)


def test_transferencia_duas_pernas(world):
    client, ids, _factory, login = world
    almoxarife, externo = login("almoxarife"), login("externo")
    assert movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"], "entrada", 10, 5
    ).status_code == 201
    # Tipos de sistema não são entrada direta.
    for tipo in ("transferencia_entrada", "ajuste_inventario"):
        assert movimentar(
            client, almoxarife, ids["obra_a"], ids["material_id"], tipo, 1, 5
        ).status_code == 422
    # Sem acesso ao destino não transfere.
    assert movimentar(
        client, externo, ids["obra_b"], ids["material_id"],
        "transferencia_saida", 1, obra_destino_id=ids["obra_a"],
    ).status_code == 403
    transferencia = movimentar(
        client, almoxarife, ids["obra_a"], ids["material_id"],
        "transferencia_saida", 4, obra_destino_id=ids["obra_b"],
    )
    assert transferencia.status_code == 201, transferencia.text
    assert transferencia.json()["obra_destino_id"] == ids["obra_b"]
    assert Decimal(str(saldo(client, almoxarife, ids["obra_a"], ids["material_id"])["quantidade"])) == Decimal("6")
    destino = saldo(client, almoxarife, ids["obra_b"], ids["material_id"])
    assert Decimal(str(destino["quantidade"])) == Decimal("4")
    assert Decimal(str(destino["custo_medio"])) == Decimal("5.00")


# --- 18. PBKDF2 / sessionmaker ----------------------------------------------

def test_pbkdf2_rounds_e_hash_antigo():
    assert PBKDF2_ROUNDS == 600_000
    novo = pwd_context.hash("SenhaQualquer123!")
    assert "$600000$" in novo
    from passlib.context import CryptContext

    antigo = CryptContext(
        schemes=["pbkdf2_sha256"], pbkdf2_sha256__default_rounds=29_000
    ).hash("SenhaQualquer123!")
    assert pwd_context.verify("SenhaQualquer123!", antigo)


def test_sessionmaker_puro_sem_scoped():
    assert not hasattr(SessionLocal, "remove")


def test_sqlite_foreign_keys_pragma(world):
    _client, _ids, factory, _login = world
    db = factory()
    assert db.execute(__import__("sqlalchemy").text("PRAGMA foreign_keys")).scalar() == 1
    db.close()


# --- 14. Migration 0002 ------------------------------------------------------

def _alembic(db_path, *args):
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{db_path}",
        "ENVIRONMENT": "development",
    }
    result = subprocess.run(
        [str(Path(sys.executable).parent / "alembic"), *args],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_migration_banco_vazio(tmp_path):
    db_path = tmp_path / "fresh.db"
    _alembic(db_path, "upgrade", "head")
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
        "0002_backend_hardening"
    )
    fk = conn.execute("PRAGMA foreign_key_list(itens_pedido_compra)").fetchall()
    assert {row[6] for row in fk} == {"CASCADE", "RESTRICT"}
    conn.close()


LEGACY_DDL = """
CREATE TABLE perfis (id INTEGER PRIMARY KEY, nome VARCHAR(50) UNIQUE NOT NULL,
  descricao VARCHAR(200), permissoes JSON NOT NULL);
CREATE TABLE usuarios (id INTEGER PRIMARY KEY, nome VARCHAR(100) NOT NULL,
  email VARCHAR(150) UNIQUE NOT NULL, senha_hash VARCHAR(255) NOT NULL,
  perfil_id INTEGER NOT NULL REFERENCES perfis(id), ativo BOOLEAN NOT NULL,
  created_at DATETIME, updated_at DATETIME);
CREATE TABLE obras (id INTEGER PRIMARY KEY, codigo VARCHAR(30) UNIQUE NOT NULL,
  nome VARCHAR(100) NOT NULL, descricao TEXT, endereco VARCHAR(200),
  responsavel_id INTEGER REFERENCES usuarios(id), status VARCHAR(20),
  created_at DATETIME, updated_at DATETIME);
CREATE TABLE obras_usuarios (id INTEGER PRIMARY KEY,
  obra_id INTEGER NOT NULL REFERENCES obras(id),
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id), papel VARCHAR(50),
  UNIQUE(obra_id, usuario_id));
CREATE TABLE categorias_material (id INTEGER PRIMARY KEY,
  nome VARCHAR(80) UNIQUE NOT NULL, descricao VARCHAR(200));
CREATE TABLE unidades_medida (id INTEGER PRIMARY KEY,
  sigla VARCHAR(10) UNIQUE NOT NULL, descricao VARCHAR(100));
CREATE TABLE materiais (id INTEGER PRIMARY KEY, codigo VARCHAR(30) UNIQUE NOT NULL,
  nome VARCHAR(100) NOT NULL, descricao TEXT,
  categoria_id INTEGER NOT NULL REFERENCES categorias_material(id),
  unidade_id INTEGER NOT NULL REFERENCES unidades_medida(id),
  estoque_minimo NUMERIC(10,2) NOT NULL, estoque_maximo NUMERIC(10,2) NOT NULL,
  custo_medio NUMERIC(12,2) NOT NULL, ativo BOOLEAN NOT NULL,
  created_at DATETIME, updated_at DATETIME,
  CHECK (estoque_minimo >= 0), CHECK (estoque_maximo >= 0),
  CHECK (custo_medio >= 0));
CREATE TABLE fornecedores (id INTEGER PRIMARY KEY, razao_social VARCHAR(150) NOT NULL,
  cnpj VARCHAR(18) UNIQUE NOT NULL, contato VARCHAR(100), telefone VARCHAR(20),
  email VARCHAR(150), endereco VARCHAR(200), ativo BOOLEAN NOT NULL,
  created_at DATETIME, updated_at DATETIME);
CREATE TABLE estoques (id INTEGER PRIMARY KEY,
  obra_id INTEGER NOT NULL REFERENCES obras(id),
  material_id INTEGER NOT NULL REFERENCES materiais(id),
  quantidade NUMERIC(12,2) NOT NULL, custo_medio NUMERIC(12,2) NOT NULL,
  updated_at DATETIME, UNIQUE(obra_id, material_id),
  CHECK (quantidade >= 0), CHECK (custo_medio >= 0));
CREATE TABLE movimentacoes_estoque (id INTEGER PRIMARY KEY,
  estoque_id INTEGER NOT NULL REFERENCES estoques(id),
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  tipo VARCHAR(30) NOT NULL, quantidade NUMERIC(12,2) NOT NULL,
  valor_unitario NUMERIC(12,2), documento VARCHAR(100), observacao TEXT,
  created_at DATETIME, CHECK (quantidade > 0));
CREATE TABLE solicitacoes_material (id INTEGER PRIMARY KEY,
  obra_id INTEGER NOT NULL REFERENCES obras(id),
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  material_id INTEGER NOT NULL REFERENCES materiais(id),
  quantidade NUMERIC(12,2) NOT NULL, justificativa TEXT, status VARCHAR(20),
  aprovado_por INTEGER REFERENCES usuarios(id),
  created_at DATETIME, updated_at DATETIME, CHECK (quantidade > 0));
CREATE TABLE pedidos_compra (id INTEGER PRIMARY KEY,
  fornecedor_id INTEGER NOT NULL REFERENCES fornecedores(id),
  obra_id INTEGER REFERENCES obras(id),
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id), status VARCHAR(20),
  data_pedido DATETIME, observacao TEXT, created_at DATETIME, updated_at DATETIME);
CREATE TABLE itens_pedido_compra (id INTEGER PRIMARY KEY,
  pedido_id INTEGER NOT NULL REFERENCES pedidos_compra(id),
  material_id INTEGER NOT NULL REFERENCES materiais(id),
  quantidade NUMERIC(12,2) NOT NULL, valor_unitario NUMERIC(12,2) NOT NULL,
  quantidade_recebida NUMERIC(12,2) NOT NULL,
  CHECK (quantidade > 0), CHECK (quantidade_recebida >= 0));
CREATE TABLE contagens_inventario (id INTEGER PRIMARY KEY,
  obra_id INTEGER NOT NULL REFERENCES obras(id),
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id), status VARCHAR(20),
  data_inicio DATETIME, data_fim DATETIME, observacao TEXT);
CREATE TABLE itens_contagem_inventario (id INTEGER PRIMARY KEY,
  contagem_id INTEGER NOT NULL REFERENCES contagens_inventario(id),
  material_id INTEGER NOT NULL REFERENCES materiais(id),
  quantidade_sistema NUMERIC(12,2) NOT NULL,
  quantidade_contada NUMERIC(12,2) NOT NULL, diferenca NUMERIC(12,2) NOT NULL,
  CHECK (quantidade_sistema >= 0), CHECK (quantidade_contada >= 0));
CREATE TABLE auditorias (id INTEGER PRIMARY KEY,
  usuario_id INTEGER REFERENCES usuarios(id), acao VARCHAR(100) NOT NULL,
  entidade VARCHAR(100) NOT NULL, entidade_id VARCHAR(50),
  dados_antes JSON, dados_depois JSON, ip VARCHAR(45), created_at DATETIME);
CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
INSERT INTO alembic_version VALUES ('0001_baseline');
INSERT INTO perfis VALUES (1, 'admin', NULL, '{}');
INSERT INTO usuarios VALUES (1, 'Admin', 'admin@example.com', 'x', 1, 1, NULL, NULL);
INSERT INTO obras VALUES (1, 'OBR-LEG', 'Legada', NULL, NULL, 1, NULL, NULL, NULL);
INSERT INTO categorias_material VALUES (1, 'Estrutural', NULL);
INSERT INTO unidades_medida VALUES (1, 'sc', NULL);
INSERT INTO materiais VALUES (1, 'CIM', 'Cimento', NULL, 1, 1, 0, 0, 0, 1, NULL, NULL);
INSERT INTO fornecedores VALUES (1, 'Forn', '00000000000100', NULL, NULL, NULL, NULL, 1, NULL, NULL);
INSERT INTO pedidos_compra VALUES (1, 1, 1, 1, NULL, NULL, NULL, NULL, NULL);
INSERT INTO itens_pedido_compra VALUES (1, 1, 1, 10, 5, 2);
INSERT INTO contagens_inventario VALUES (1, 1, 1, NULL, '2026-01-01', NULL, NULL);
INSERT INTO itens_contagem_inventario VALUES (1, 1, 1, 10, 9, -1);
INSERT INTO solicitacoes_material VALUES (1, 1, 1, 1, 2, NULL, NULL, NULL, NULL, NULL);
"""


def test_migration_sobre_schema_legado(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(LEGACY_DDL)
    conn.commit()
    conn.close()

    _alembic(db_path, "upgrade", "head")

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    # ativo criado e preenchido; status NULL backfilled.
    assert conn.execute("SELECT ativo FROM categorias_material").fetchone()[0] == 1
    assert conn.execute("SELECT status FROM obras").fetchone()[0] == "ativa"
    assert conn.execute("SELECT status FROM pedidos_compra").fetchone()[0] == "rascunho"
    assert conn.execute("SELECT status FROM solicitacoes_material").fetchone()[0] == "pendente"
    assert conn.execute("SELECT status FROM contagens_inventario").fetchone()[0] == "aberta"
    # FK ondelete de composição.
    fk = conn.execute("PRAGMA foreign_key_list(itens_pedido_compra)").fetchall()
    assert {row[6] for row in fk} == {"CASCADE", "RESTRICT"}
    fk = conn.execute("PRAGMA foreign_key_list(obras)").fetchall()
    assert {row[6] for row in fk} == {"SET NULL"}
    # Unique itens + check recebida<=quantidade + status NOT NULL.
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO itens_pedido_compra VALUES (2, 1, 1, 1, 5, 0)")
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE itens_pedido_compra SET quantidade_recebida = 99")
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE obras SET status = NULL")
    conn.rollback()
    # Índices de FK criados.
    indexes = {row[1] for row in conn.execute("PRAGMA index_list(pedidos_compra)")}
    assert {"ix_pedidos_compra_obra_id", "ix_pedidos_compra_usuario_id"} <= indexes
    # CASCADE de verdade: apagar o pedido apaga os itens.
    conn.execute("DELETE FROM pedidos_compra WHERE id = 1")
    assert conn.execute("SELECT COUNT(*) FROM itens_pedido_compra").fetchone()[0] == 0
    conn.close()
