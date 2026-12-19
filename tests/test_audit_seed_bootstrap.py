"""Pacote 2 da auditoria de 2026-12-19: seed seguro, bootstrap do admin
no startup (Render Free sem Shell) e auditoria funcionando.

Tudo contra SQLite temporário/em memória — nunca produção/Neon.
"""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import seed as seed_module
from app.api.deps import get_db
from app.core.config import settings
from app.main import app
from app.models import (
    Auditoria,
    Base,
    Estoque,
    Material,
    MovimentacaoEstoque,
    Obra,
    Perfil,
    Usuario,
)
from app.services.admin_seed import bootstrap_admin_on_startup, garantir_admin
from app.services.auditoria import AuditoriaService, registrar_auditoria
from app.services.usuario import pwd_context

ADMIN_EMAIL = "admin.seed@example.com"
ADMIN_SENHA = "SenhaForte123!seed"


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture()
def seed_env(monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", ADMIN_SENHA)
    monkeypatch.delenv("SEED_DEMO", raising=False)
    monkeypatch.delenv("SEED_ADMIN_RESET_PASSWORD", raising=False)
    monkeypatch.delenv("SEED_ADMIN_ON_STARTUP", raising=False)
    return monkeypatch


# ---------------------------------------------------------------- seed admin

def test_seed_sem_flag_demo_cria_so_admin_e_e_idempotente(db, seed_env):
    resumo1 = seed_module.run_seed(session=db)
    resumo2 = seed_module.run_seed(session=db)

    assert resumo1 == {"admin": "criado", "demo": False}
    assert resumo2 == {"admin": "ja_admin", "demo": False}
    assert db.query(Usuario).count() == 1
    assert db.query(Perfil).count() == 3
    # Sem SEED_DEMO nenhum dado de demonstração entra.
    assert db.query(Obra).count() == 0
    assert db.query(Material).count() == 0
    admin = db.query(Usuario).filter_by(email=ADMIN_EMAIL).one()
    assert admin.perfil.nome == "admin" and admin.ativo
    assert pwd_context.verify(ADMIN_SENHA, admin.senha_hash)


def test_seed_promove_e_reativa_sem_trocar_senha(db, seed_env):
    perfil = Perfil(nome="operador", permissoes={})
    db.add(perfil)
    db.flush()
    usuario = Usuario(
        nome="Existente", email=ADMIN_EMAIL,
        senha_hash=pwd_context.hash("SenhaAntiga123!"),
        perfil_id=perfil.id, ativo=False,
    )
    db.add(usuario)
    db.commit()
    hash_antes = usuario.senha_hash

    resumo = seed_module.run_seed(session=db)

    assert resumo["admin"] == "promovido"
    db.refresh(usuario)
    assert usuario.perfil.nome == "admin"
    assert usuario.ativo is True
    assert usuario.senha_hash == hash_antes  # senha preservada


def test_seed_reset_de_senha_so_com_flag_explicita(db, seed_env):
    seed_module.run_seed(session=db)
    hash_antes = db.query(Usuario).one().senha_hash

    seed_env.setenv("SEED_ADMIN_PASSWORD", "OutraSenha456!seed")
    seed_module.run_seed(session=db)
    assert db.query(Usuario).one().senha_hash == hash_antes

    seed_env.setenv("SEED_ADMIN_RESET_PASSWORD", "true")
    resumo = seed_module.run_seed(session=db)
    assert resumo["admin"] == "senha_redefinida"
    admin = db.query(Usuario).one()
    assert pwd_context.verify("OutraSenha456!seed", admin.senha_hash)


def test_seed_senha_curta_falha_sem_gravar_nada(db, seed_env):
    seed_env.setenv("SEED_ADMIN_PASSWORD", "curta")
    with pytest.raises(RuntimeError):
        seed_module.run_seed(session=db)
    # Transacional: nem perfis nem usuário ficam gravados pela metade.
    assert db.query(Usuario).count() == 0
    assert db.query(Perfil).count() == 0


def test_seed_sem_email_falha_com_mensagem_clara(db, seed_env):
    seed_env.delenv("SEED_ADMIN_EMAIL")
    with pytest.raises(RuntimeError, match="SEED_ADMIN_EMAIL"):
        seed_module.run_seed(session=db)
    assert db.query(Usuario).count() == 0


# ------------------------------------------------------------------ seed demo

def test_seed_demo_duas_vezes_nao_duplica_nem_sobrescreve(db, seed_env):
    seed_env.setenv("SEED_DEMO", "true")
    seed_module.run_seed(session=db)

    contagens1 = {
        modelo.__tablename__: db.query(modelo).count()
        for modelo in (Obra, Material, Estoque, MovimentacaoEstoque, Auditoria, Usuario)
    }
    obra = db.query(Obra).filter_by(codigo="OBR-001").one()
    material = db.query(Material).filter_by(codigo="MAT-001").one()
    estoque = db.query(Estoque).filter_by(obra_id=obra.id, material_id=material.id).one()
    # 100 inicial + entrada 10 - saída 5.
    assert estoque.quantidade == Decimal("105.00")

    # Simula uso real depois do primeiro seed.
    estoque.quantidade = Decimal("999.00")
    obra.nome = "Nome alterado em produção"
    db.commit()

    seed_module.run_seed(session=db)

    contagens2 = {
        modelo.__tablename__: db.query(modelo).count()
        for modelo in (Obra, Material, Estoque, MovimentacaoEstoque, Auditoria, Usuario)
    }
    assert contagens1 == contagens2
    db.refresh(estoque)
    db.refresh(obra)
    assert estoque.quantidade == Decimal("999.00")  # saldo real intacto
    assert obra.nome == "Nome alterado em produção"


# ------------------------------------------------------------------ bootstrap

def test_bootstrap_desligado_nao_cria_nada(session_factory, seed_env):
    assert bootstrap_admin_on_startup(session_factory) == "desligado"
    db = session_factory()
    assert db.query(Usuario).count() == 0
    db.close()


def test_bootstrap_ligado_cria_e_segunda_subida_nao_duplica(session_factory, seed_env):
    seed_env.setenv("SEED_ADMIN_ON_STARTUP", "true")
    assert bootstrap_admin_on_startup(session_factory) == "criado"
    assert bootstrap_admin_on_startup(session_factory) == "ja_admin"
    db = session_factory()
    assert db.query(Usuario).count() == 1
    admin = db.query(Usuario).one()
    assert admin.perfil.nome == "admin"
    assert pwd_context.verify(ADMIN_SENHA, admin.senha_hash)
    db.close()


def test_bootstrap_com_senha_curta_loga_erro_e_nao_derruba(session_factory, seed_env):
    seed_env.setenv("SEED_ADMIN_ON_STARTUP", "true")
    seed_env.setenv("SEED_ADMIN_PASSWORD", "curta")
    # Decisão documentada: erro de configuração não derruba a API.
    assert bootstrap_admin_on_startup(session_factory) == "erro"
    db = session_factory()
    assert db.query(Usuario).count() == 0
    db.close()


def test_garantir_admin_exige_senha_minima_na_criacao(db):
    with pytest.raises(RuntimeError):
        garantir_admin(db, "novo@example.com", "curta")
    db.rollback()


# ------------------------------------------------------------------ auditoria

def test_registrar_grava_campos_do_model_e_sanitiza(db):
    perfil = Perfil(nome="admin", permissoes={})
    db.add(perfil)
    db.flush()
    usuario = Usuario(
        nome="Admin", email="a@example.com", senha_hash="x",
        perfil_id=perfil.id, ativo=True,
    )
    db.add(usuario)
    db.commit()

    registro = AuditoriaService(db).registrar(
        entidade="Material", entidade_id=7, acao="atualizar",
        usuario_id=usuario.id,
        dados_antes={"custo_medio": Decimal("10.00"), "senha_hash": "segredo"},
        dados_depois={"custo_medio": Decimal("12.50")},
        ip="127.0.0.1",
        commit=True,
    )
    assert registro is not None
    gravado = db.query(Auditoria).one()
    assert gravado.acao == "ATUALIZAR"
    assert gravado.entidade_id == "7"
    assert gravado.dados_antes == {"custo_medio": "10.00"}  # sem segredo
    assert gravado.dados_depois == {"custo_medio": "12.50"}
    assert gravado.ip == "127.0.0.1"


def test_registrar_invalido_nao_quebra_o_chamador(db):
    assert registrar_auditoria(db, entidade="", entidade_id=1, acao="CRIAR") is None
    assert registrar_auditoria(db, entidade="Obra", entidade_id=1, acao="") is None
    assert db.query(Auditoria).count() == 0


@pytest.fixture()
def api(session_factory, monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "audit-seed-test-secret-1234567890abcdef")
    db = session_factory()
    perfil = Perfil(nome="admin", permissoes={"admin": True})
    db.add(perfil)
    db.flush()
    admin = Usuario(
        nome="Admin", email=ADMIN_EMAIL,
        senha_hash=pwd_context.hash(ADMIN_SENHA),
        perfil_id=perfil.id, ativo=True,
    )
    db.add(admin)
    db.commit()
    admin_id = admin.id
    db.close()

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app, raise_server_exceptions=False)
    login = client.post(
        "/api/v1/auth/login",
        data={"username": ADMIN_EMAIL, "password": ADMIN_SENHA},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    yield client, headers, admin_id, session_factory
    app.dependency_overrides.clear()


def test_operacao_gera_auditoria_e_rota_entidade_responde(api):
    client, headers, admin_id, session_factory = api

    criada = client.post(
        "/api/v1/obras/",
        json={"codigo": "OBR-AUD", "nome": "Obra Auditada"},
        headers=headers,
    )
    assert criada.status_code == 201, criada.text
    obra_id = criada.json()["id"]

    # Rota antes inalcançável (/{id} capturava "entidade" -> 422).
    por_entidade = client.get("/api/v1/auditoria/entidade/Obra", headers=headers)
    assert por_entidade.status_code == 200, por_entidade.text
    registros = por_entidade.json()
    criacao = [r for r in registros if r["acao"] == "CRIAR" and r["entidade_id"] == str(obra_id)]
    assert len(criacao) == 1
    assert criacao[0]["usuario_id"] == admin_id
    assert criacao[0]["dados_depois"]["codigo"] == "OBR-AUD"

    detalhe = client.get(f"/api/v1/auditoria/{criacao[0]['id']}", headers=headers)
    assert detalhe.status_code == 200

    db = session_factory()
    assert db.query(Auditoria).filter_by(entidade="Obra", acao="CRIAR").count() == 1
    db.close()


def test_movimentacao_gera_auditoria(api):
    client, headers, admin_id, session_factory = api
    obra = client.post(
        "/api/v1/obras/", json={"codigo": "OBR-MOV", "nome": "Obra Mov"},
        headers=headers,
    ).json()
    categoria = client.post(
        "/api/v1/materiais/categorias", json={"nome": "Estrutural"}, headers=headers
    )
    unidade = client.post(
        "/api/v1/materiais/unidades", json={"sigla": "SC"}, headers=headers
    )
    material = client.post(
        "/api/v1/materiais/",
        json={
            "codigo": "MAT-AUD", "nome": "Cimento",
            "categoria_id": categoria.json()["id"],
            "unidade_id": unidade.json()["id"],
        },
        headers=headers,
    )
    assert material.status_code in (200, 201), material.text

    mov = client.post(
        "/api/v1/movimentacoes/",
        json={
            "obra_id": obra["id"], "material_id": material.json()["id"],
            "tipo": "entrada", "quantidade": "10", "valor_unitario": "25.00",
        },
        headers=headers,
    )
    assert mov.status_code in (200, 201), mov.text

    db = session_factory()
    registro = (
        db.query(Auditoria)
        .filter_by(entidade="MovimentacaoEstoque", acao="MOVIMENTAR")
        .one()
    )
    assert registro.usuario_id == admin_id
    assert Decimal(registro.dados_depois["saldo_resultante"]) == Decimal("10")
    db.close()


def test_falha_de_auditoria_nao_quebra_operacao(api, monkeypatch):
    client, headers, _admin_id, _factory = api

    def explodir(*args, **kwargs):
        raise RuntimeError("auditoria fora do ar")

    monkeypatch.setattr("app.services.auditoria.registrar_auditoria", explodir)
    criada = client.post(
        "/api/v1/obras/",
        json={"codigo": "OBR-SEM-AUD", "nome": "Obra sem auditoria"},
        headers=headers,
    )
    assert criada.status_code == 201, criada.text
