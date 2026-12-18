"""
Script de seed para popular o banco de dados com dados de exemplo.
Uso:
  python scripts/seed.py      (a partir da raiz do projeto)
  python -m scripts.seed      (alternativa)

Requer que a aplicação esteja configurada e o banco criado.
"""

import sys
from pathlib import Path
from datetime import datetime, date

# Adiciona a raiz do projeto ao sys.path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

# Importações da aplicação
from app.core.database import SessionLocal, engine, Base
from app.services.usuario import pwd_context
import os

from app.models import (
    Perfil,
    Usuario,
    Obra,
    CategoriaMaterial,
    UnidadeMedida,
    Fornecedor,
    Material,
    Estoque,
    MovimentacaoEstoque,
    SolicitacaoMaterial,
    PedidoCompra,
    ItemPedidoCompra,
    ContagemInventario,
    ItemContagemInventario,
    Auditoria,
)

# ------------------------------------------------------------
# DADOS DE EXEMPLO
# ------------------------------------------------------------

def criar_perfis(session):
    """Cria perfis básicos se não existirem."""
    perfis = [
        {"nome": "admin", "descricao": "Administrador do sistema", "permissoes": {"admin": True}},
        {"nome": "gestor", "descricao": "Gestor de obras", "permissoes": {"ler": True, "escrever": True}},
        {"nome": "operador", "descricao": "Operador de estoque", "permissoes": {"ler": True, "escrever": False}},
    ]
    for p in perfis:
        perfil = session.query(Perfil).filter_by(nome=p["nome"]).first()
        if not perfil:
            perfil = Perfil(**p)
            session.add(perfil)
            session.flush()
            print(f"Perfil criado: {p['nome']}")
        else:
            print(f"Perfil já existe: {p['nome']}")
    return session.query(Perfil).all()


def garantir_admin(session, perfis):
    """Garante que o usuário admin exista e tenha um perfil adequado."""
    admin = session.query(Usuario).filter_by(email=os.getenv("SEED_ADMIN_EMAIL", "admin@teste.com")).first()
    if not admin:
        perfil_admin = next((p for p in perfis if p.nome == "admin"), None)
        if not perfil_admin:
            perfil_admin = Perfil(nome="admin", descricao="Administrador", permissoes={"admin": True})
            session.add(perfil_admin)
            session.flush()
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "")
        if len(admin_password) < 12:
            raise RuntimeError("Defina SEED_ADMIN_PASSWORD com pelo menos 12 caracteres.")
        admin = Usuario(
            nome="Administrador",
            email=os.getenv("SEED_ADMIN_EMAIL", "admin@teste.com"),
            senha_hash=pwd_context.hash(admin_password),
            perfil_id=perfil_admin.id,
            ativo=True,
        )
        session.add(admin)
        session.flush()
        print("Usuário administrador criado. Credenciais não são exibidas por segurança.")
    else:
        if not admin.perfil_id:
            perfil_admin = next((p for p in perfis if p.nome == "admin"), None)
            if perfil_admin:
                admin.perfil_id = perfil_admin.id
                session.add(admin)
                session.flush()
        print("Usuário admin já existe.")
    return admin


def criar_obras(session):
    """Cria obras de exemplo."""
    obras = [
        {"codigo": "OBR-001", "nome": "Edifício Central", "descricao": "Obra do edifício central",
         "endereco": "Av. Paulista, 1000", "status": "ativa"},
        {"codigo": "OBR-002", "nome": "Reforma do Escritório", "descricao": "Reforma do escritório da matriz",
         "endereco": "Rua das Flores, 200", "status": "ativa"},
        {"codigo": "OBR-003", "nome": "Residencial Verde", "descricao": "Residencial com 20 unidades",
         "endereco": "Rua das Palmeiras, 300", "status": "planejada"},
    ]
    for o in obras:
        obra = session.query(Obra).filter_by(codigo=o["codigo"]).first()
        if not obra:
            obra = Obra(**o)
            session.add(obra)
            session.flush()
            print(f"Obra criada: {o['codigo']}")
        else:
            print(f"Obra já existe: {o['codigo']}")
    return session.query(Obra).all()


def criar_categorias(session):
    """Cria categorias de materiais."""
    categorias = [
        {"nome": "Hidráulica", "descricao": "Tubos, conexões, registros"},
        {"nome": "Elétrica", "descricao": "Fios, disjuntores, tomadas"},
        {"nome": "Estrutural", "descricao": "Cimento, areia, brita"},
        {"nome": "Acabamento", "descricao": "Tinta, cerâmica, gesso"},
    ]
    for c in categorias:
        cat = session.query(CategoriaMaterial).filter_by(nome=c["nome"]).first()
        if not cat:
            cat = CategoriaMaterial(**c)
            session.add(cat)
            session.flush()
            print(f"Categoria criada: {c['nome']}")
        else:
            print(f"Categoria já existe: {c['nome']}")
    return session.query(CategoriaMaterial).all()


def criar_unidades(session):
    """Cria unidades de medida."""
    unidades = [
        {"sigla": "UN", "descricao": "Unidade"},
        {"sigla": "M", "descricao": "Metro"},
        {"sigla": "KG", "descricao": "Quilograma"},
        {"sigla": "LT", "descricao": "Litro"},
        {"sigla": "SC", "descricao": "Saco"},
    ]
    for u in unidades:
        un = session.query(UnidadeMedida).filter_by(sigla=u["sigla"]).first()
        if not un:
            un = UnidadeMedida(**u)
            session.add(un)
            session.flush()
            print(f"Unidade criada: {u['sigla']}")
        else:
            print(f"Unidade já existe: {u['sigla']}")
    return session.query(UnidadeMedida).all()


def criar_fornecedores(session):
    """Cria fornecedores."""
    fornecedores = [
        {"cnpj": "12345678000101", "razao_social": "Fornecedora A", "email": "contato@fornecedoraA.com",
         "telefone": "11-9999-0000", "endereco": "Rua Industrial, 1", "ativo": True},
        {"cnpj": "98765432000101", "razao_social": "Fornecedora B", "email": "contato@fornecedoraB.com",
         "telefone": "11-8888-0000", "endereco": "Av. Comercial, 2", "ativo": True},
        {"cnpj": "45678912000101", "razao_social": "Fornecedora C", "email": "contato@fornecedoraC.com",
         "telefone": "11-7777-0000", "endereco": "Rua dos Fornecedores, 3", "ativo": True},
    ]
    for f in fornecedores:
        forn = session.query(Fornecedor).filter_by(cnpj=f["cnpj"]).first()
        if not forn:
            forn = Fornecedor(**f)
            session.add(forn)
            session.flush()
            print(f"Fornecedor criado: {f['razao_social']}")
        else:
            print(f"Fornecedor já existe: {f['razao_social']}")
    return session.query(Fornecedor).all()


def criar_materiais(session):
    """Cria materiais associados a categorias e unidades."""
    categorias = session.query(CategoriaMaterial).all()
    unidades = session.query(UnidadeMedida).all()

    materiais = [
        {"codigo": "MAT-001", "nome": "Tubo PVC 50mm", "categoria_nome": "Hidráulica", "unidade_sigla": "M",
         "estoque_minimo": 10, "estoque_maximo": 100, "custo_medio": 12.50, "ativo": True},
        {"codigo": "MAT-002", "nome": "Cabo 2,5mm", "categoria_nome": "Elétrica", "unidade_sigla": "M",
         "estoque_minimo": 20, "estoque_maximo": 200, "custo_medio": 3.80, "ativo": True},
        {"codigo": "MAT-003", "nome": "Saco de Cimento 50kg", "categoria_nome": "Estrutural", "unidade_sigla": "SC",
         "estoque_minimo": 5, "estoque_maximo": 50, "custo_medio": 28.00, "ativo": True},
        {"codigo": "MAT-004", "nome": "Tinta Acrílica Branca 18L", "categoria_nome": "Acabamento", "unidade_sigla": "LT",
         "estoque_minimo": 2, "estoque_maximo": 20, "custo_medio": 180.00, "ativo": True},
        {"codigo": "MAT-005", "nome": "Registro 1/2 pol", "categoria_nome": "Hidráulica", "unidade_sigla": "UN",
         "estoque_minimo": 5, "estoque_maximo": 50, "custo_medio": 15.00, "ativo": True},
        {"codigo": "MAT-006", "nome": "Disjuntor 10A", "categoria_nome": "Elétrica", "unidade_sigla": "UN",
         "estoque_minimo": 10, "estoque_maximo": 100, "custo_medio": 22.00, "ativo": True},
    ]

    for mat in materiais:
        cat_nome = mat.pop("categoria_nome", None)
        un_sigla = mat.pop("unidade_sigla", None)

        categoria = next((c for c in categorias if c.nome == cat_nome), None)
        unidade = next((u for u in unidades if u.sigla == un_sigla), None)

        if not categoria or not unidade:
            print(f"Erro: Categoria ou unidade não encontrada para material {mat['codigo']}")
            continue

        material = session.query(Material).filter_by(codigo=mat["codigo"]).first()
        if not material:
            material = Material(**mat, categoria_id=categoria.id, unidade_id=unidade.id)
            session.add(material)
            session.flush()
            print(f"Material criado: {material.codigo}")
        else:
            print(f"Material já existe: {material.codigo}")

    return session.query(Material).all()


def criar_estoque_inicial(session, obras, materiais, admin):
    """Cria registros de estoque inicial para cada obra e material."""
    for obra in obras:
        for material in materiais:
            estoque = session.query(Estoque).filter_by(
                obra_id=obra.id, material_id=material.id
            ).first()
            if not estoque:
                estoque = Estoque(
                    obra_id=obra.id,
                    material_id=material.id,
                    quantidade=100,
                    custo_medio=material.custo_medio,
                )
                session.add(estoque)
                session.flush()
                print(f"Estoque criado: Obra {obra.codigo} + Material {material.codigo}")
            else:
                print(f"Estoque já existe: Obra {obra.codigo} + Material {material.codigo}")


def criar_movimentacoes_exemplo(session, obras, materiais):
    """Cria algumas movimentações de exemplo (entrada e saída)."""
    for obra in obras[:2]:
        for material in materiais[:2]:
            estoque = session.query(Estoque).filter_by(
                obra_id=obra.id, material_id=material.id
            ).first()
            if not estoque:
                continue

            mov_entrada = MovimentacaoEstoque(
                obra_id=obra.id,
                material_id=material.id,
                tipo="entrada",
                quantidade=10,
                valor_unitario=material.custo_medio,
                documento="NF-001",
                observacao="Entrada inicial",
            )
            session.add(mov_entrada)

            mov_saida = MovimentacaoEstoque(
                obra_id=obra.id,
                material_id=material.id,
                tipo="saida",
                quantidade=5,
                valor_unitario=None,
                documento="SAIDA-001",
                observacao="Saída para produção",
            )
            session.add(mov_saida)

    # Atualiza saldos após movimentações
    for obra in obras[:2]:
        for material in materiais[:2]:
            estoque = session.query(Estoque).filter_by(
                obra_id=obra.id, material_id=material.id
            ).first()
            if estoque:
                entradas = sum(
                    m.quantidade for m in session.query(MovimentacaoEstoque).filter_by(
                        obra_id=obra.id, material_id=material.id, tipo="entrada"
                    ).all()
                )
                saidas = sum(
                    m.quantidade for m in session.query(MovimentacaoEstoque).filter_by(
                        obra_id=obra.id, material_id=material.id, tipo="saida"
                    ).all()
                )
                estoque.quantidade = 100 + entradas - saidas
                print(f"Saldo atualizado: Obra {obra.codigo} Material {material.codigo} -> {estoque.quantidade}")

    print("Movimentações criadas com sucesso.")


def criar_solicitacoes_exemplo(session, obras, materiais, admin):
    """Cria algumas solicitações de materiais."""
    solicitacoes = [
        {"obra": obras[0], "material": materiais[0], "quantidade": 2, "justificativa": "Necessário para obra 1"},
        {"obra": obras[1], "material": materiais[1], "quantidade": 5, "justificativa": "Reposição de estoque"},
    ]
    for sol in solicitacoes:
        solicitacao = session.query(SolicitacaoMaterial).filter_by(
            obra_id=sol["obra"].id,
            material_id=sol["material"].id,
            justificativa=sol["justificativa"],
        ).first()
        if not solicitacao:
            solicitacao = SolicitacaoMaterial(
                obra_id=sol["obra"].id,
                material_id=sol["material"].id,
                usuario_id=admin.id,
                quantidade=sol["quantidade"],
                justificativa=sol["justificativa"],
            )
            session.add(solicitacao)
            session.flush()
            print(f"Solicitação criada: Obra {sol['obra'].codigo} - Material {sol['material'].codigo}")
        else:
            print(f"Solicitação já existe: Obra {sol['obra'].codigo} - Material {sol['material'].codigo}")


def criar_pedidos_exemplo(session, obras, materiais, fornecedores):
    """Cria um pedido de compra com itens."""
    pedido = session.query(PedidoCompra).filter_by(numero="PED-001").first()
    if not pedido:
        pedido = PedidoCompra(
            obra_id=obras[0].id,
            fornecedor_id=fornecedores[0].id,
            numero="PED-001",
            data_emissao=date.today(),
            status="pendente",
        )
        session.add(pedido)
        session.flush()
        print("Pedido de compra criado: PED-001")

        item1 = ItemPedidoCompra(
            pedido_id=pedido.id,
            material_id=materiais[0].id,
            quantidade=10,
            preco_unitario=materiais[0].custo_medio,
            subtotal=10 * materiais[0].custo_medio,
        )
        session.add(item1)
        item2 = ItemPedidoCompra(
            pedido_id=pedido.id,
            material_id=materiais[1].id,
            quantidade=5,
            preco_unitario=materiais[1].custo_medio,
            subtotal=5 * materiais[1].custo_medio,
        )
        session.add(item2)
        print("Itens do pedido criados.")
    else:
        print("Pedido de compra PED-001 já existe.")


def criar_contagens_exemplo(session, obras, materiais, admin):
    """Cria uma contagem de inventário com itens."""
    contagem = session.query(ContagemInventario).filter_by(obra_id=obras[0].id, status="pendente").first()
    if not contagem:
        contagem = ContagemInventario(
            obra_id=obras[0].id,
            data_inicio=datetime.now(),
            data_fim=None,
            status="pendente",
            usuario_responsavel_id=admin.id,
            observacao="Contagem inicial",
        )
        session.add(contagem)
        session.flush()
        print("Contagem de inventário criada.")

        for material in materiais[:2]:
            item = ItemContagemInventario(
                contagem_id=contagem.id,
                material_id=material.id,
                quantidade_contada=90,
                quantidade_sistema=100,
                diferenca=-10,
            )
            session.add(item)
        print("Itens da contagem criados.")
    else:
        print("Contagem de inventário já existe.")


def criar_auditorias_exemplo(session, admin):
    """Cria registros de auditoria."""
    auditorias = [
        {"usuario_id": admin.id, "acao": "LOGIN", "entidade": "Usuario", "entidade_id": admin.id, "detalhes": "Login efetuado"},
        {"usuario_id": admin.id, "acao": "CRIAR", "entidade": "Perfil", "entidade_id": 1, "detalhes": "Criação de perfil admin"},
        {"usuario_id": admin.id, "acao": "ATUALIZAR", "entidade": "Material", "entidade_id": 1, "detalhes": "Alteração de custo médio"},
    ]
    for aud in auditorias:
        registro = session.query(Auditoria).filter_by(
            usuario_id=aud["usuario_id"],
            acao=aud["acao"],
            entidade=aud["entidade"],
            entidade_id=aud["entidade_id"],
        ).first()
        if not registro:
            registro = Auditoria(**aud)
            session.add(registro)
            session.flush()
            print(f"Auditoria criada: {aud['acao']} - {aud['entidade']}")
        else:
            print(f"Auditoria já existe: {aud['acao']} - {aud['entidade']}")


# ------------------------------------------------------------
# FUNÇÃO PRINCIPAL
# ------------------------------------------------------------

def run_seed():
    """Executa o seed no banco de dados."""
    Base.metadata.create_all(bind=engine)  # Cria tabelas se não existirem
    session = SessionLocal()
    try:
        print("Iniciando seed...")

        perfis = criar_perfis(session)
        session.commit()

        admin = garantir_admin(session, perfis)
        session.commit()

        obras = criar_obras(session)
        session.commit()

        criar_categorias(session)
        session.commit()
        criar_unidades(session)
        session.commit()

        fornecedores = criar_fornecedores(session)
        session.commit()

        materiais = criar_materiais(session)
        session.commit()

        criar_estoque_inicial(session, obras, materiais, admin)
        session.commit()

        criar_movimentacoes_exemplo(session, obras, materiais)
        session.commit()

        criar_solicitacoes_exemplo(session, obras, materiais, admin)
        session.commit()

        criar_pedidos_exemplo(session, obras, materiais, fornecedores)
        session.commit()

        criar_contagens_exemplo(session, obras, materiais, admin)
        session.commit()

        criar_auditorias_exemplo(session, admin)
        session.commit()

        print("Seed concluído com sucesso!")
    except Exception as e:
        session.rollback()
        print(f"Erro durante o seed: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        session.close()


if __name__ == "__main__":
    run_seed()