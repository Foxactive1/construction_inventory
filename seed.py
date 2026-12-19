"""
Seed seguro do construction_inventory (item 2 da auditoria de 2026-12-19).

Uso:
  python seed.py

Comportamento:

- **Admin (produção)**: sempre garante perfis base + administrador a
  partir de ``SEED_ADMIN_EMAIL``/``SEED_ADMIN_PASSWORD`` (senha >= 12,
  sem email/senha padrão). Idempotente: usuário existente é promovido a
  admin e reativado, com a senha preservada; redefinir a senha exige a
  flag explícita ``SEED_ADMIN_RESET_PASSWORD=true``.
- **Demo**: dados de exemplo (obras, materiais, estoque, movimentações,
  solicitação, pedido, contagem, auditoria) só são criados com a flag
  explícita ``SEED_DEMO=true``. Sem a flag, nenhum dado demo é criado.
  O demo é idempotente (rodar 2x não duplica nem quebra) e **nunca
  sobrescreve** registro/saldo pré-existente: só cria o que falta, e
  movimentações demo só entram em estoque criado na mesma execução.
- **Transacional**: tudo roda numa única transação. Se qualquer etapa
  falhar, nada é gravado (sem o commit parcial silencioso da versão
  antiga) e o processo sai com código 1 e mensagem clara.

Em produção no Render (plano Free, sem Shell), o caminho principal é o
bootstrap no startup da API (``SEED_ADMIN_ON_STARTUP=true``; ver README).
Rodar este script localmente apontando para o Neon é só alternativa.
"""

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from app.models import (
    Auditoria,
    CategoriaMaterial,
    ContagemInventario,
    Estoque,
    Fornecedor,
    ItemContagemInventario,
    ItemPedidoCompra,
    Material,
    MovimentacaoEstoque,
    Obra,
    PedidoCompra,
    SolicitacaoMaterial,
    StatusContagem,
    StatusObra,
    StatusPedidoCompra,
    TipoMovimentacao,
    UnidadeMedida,
)
from app.services.admin_seed import env_flag, garantir_admin

MARCA_DEMO = "[seed-demo]"


# ------------------------------------------------------------
# DEMO — só com SEED_DEMO=true; cria apenas o que falta
# ------------------------------------------------------------

def _obras_demo(session):
    dados = [
        {"codigo": "OBR-001", "nome": "Edifício Central", "descricao": "Obra do edifício central",
         "endereco": "Av. Paulista, 1000", "status": StatusObra.ATIVA},
        {"codigo": "OBR-002", "nome": "Reforma do Escritório", "descricao": "Reforma do escritório da matriz",
         "endereco": "Rua das Flores, 200", "status": StatusObra.ATIVA},
        # "planejada" não existe no enum StatusObra (quebrava o seed antigo).
        {"codigo": "OBR-003", "nome": "Residencial Verde", "descricao": "Residencial com 20 unidades",
         "endereco": "Rua das Palmeiras, 300", "status": StatusObra.PARALISADA},
    ]
    obras = {}
    for item in dados:
        obra = session.query(Obra).filter_by(codigo=item["codigo"]).first()
        if obra is None:
            obra = Obra(**item)
            session.add(obra)
            session.flush()
            print(f"Obra demo criada: {item['codigo']}")
        obras[item["codigo"]] = obra
    return obras


def _categorias_unidades_demo(session):
    categorias = {}
    for nome, descricao in [
        ("Hidráulica", "Tubos, conexões, registros"),
        ("Elétrica", "Fios, disjuntores, tomadas"),
        ("Estrutural", "Cimento, areia, brita"),
        ("Acabamento", "Tinta, cerâmica, gesso"),
    ]:
        categoria = session.query(CategoriaMaterial).filter_by(nome=nome).first()
        if categoria is None:
            categoria = CategoriaMaterial(nome=nome, descricao=descricao)
            session.add(categoria)
            session.flush()
        categorias[nome] = categoria

    unidades = {}
    for sigla, descricao in [
        ("UN", "Unidade"), ("M", "Metro"), ("KG", "Quilograma"),
        ("LT", "Litro"), ("SC", "Saco"),
    ]:
        unidade = session.query(UnidadeMedida).filter_by(sigla=sigla).first()
        if unidade is None:
            unidade = UnidadeMedida(sigla=sigla, descricao=descricao)
            session.add(unidade)
            session.flush()
        unidades[sigla] = unidade
    return categorias, unidades


def _fornecedores_demo(session):
    fornecedores = {}
    for cnpj, razao_social, email in [
        ("12345678000101", "Fornecedora A", "contato@fornecedoraA.com"),
        ("98765432000101", "Fornecedora B", "contato@fornecedoraB.com"),
        ("45678912000101", "Fornecedora C", "contato@fornecedoraC.com"),
    ]:
        fornecedor = session.query(Fornecedor).filter_by(cnpj=cnpj).first()
        if fornecedor is None:
            fornecedor = Fornecedor(
                cnpj=cnpj, razao_social=razao_social, email=email, ativo=True
            )
            session.add(fornecedor)
            session.flush()
            print(f"Fornecedor demo criado: {razao_social}")
        fornecedores[cnpj] = fornecedor
    return fornecedores


def _materiais_demo(session, categorias, unidades):
    dados = [
        ("MAT-001", "Tubo PVC 50mm", "Hidráulica", "M", "10", "100", "12.50"),
        ("MAT-002", "Cabo 2,5mm", "Elétrica", "M", "20", "200", "3.80"),
        ("MAT-003", "Saco de Cimento 50kg", "Estrutural", "SC", "5", "50", "28.00"),
        ("MAT-004", "Tinta Acrílica Branca 18L", "Acabamento", "LT", "2", "20", "180.00"),
        ("MAT-005", "Registro 1/2 pol", "Hidráulica", "UN", "5", "50", "15.00"),
        ("MAT-006", "Disjuntor 10A", "Elétrica", "UN", "10", "100", "22.00"),
    ]
    materiais = {}
    for codigo, nome, categoria, unidade, minimo, maximo, custo in dados:
        material = session.query(Material).filter_by(codigo=codigo).first()
        if material is None:
            material = Material(
                codigo=codigo,
                nome=nome,
                categoria_id=categorias[categoria].id,
                unidade_id=unidades[unidade].id,
                estoque_minimo=Decimal(minimo),
                estoque_maximo=Decimal(maximo),
                custo_medio=Decimal(custo),
                ativo=True,
            )
            session.add(material)
            session.flush()
            print(f"Material demo criado: {codigo}")
        materiais[codigo] = material
    return materiais


def _estoque_e_movimentacoes_demo(session, obras, materiais, admin):
    """Estoque inicial + movimentações, sem tocar em saldo pré-existente.

    Estoque que já existe é deixado exatamente como está (saldo real
    nunca é sobrescrito) e não recebe movimentação demo. No estoque
    criado agora, entrada/saída demo ajustam o saldo de forma
    incremental a partir do saldo inicial criado nesta execução.
    """
    for obra in obras.values():
        for material in materiais.values():
            estoque = (
                session.query(Estoque)
                .filter_by(obra_id=obra.id, material_id=material.id)
                .first()
            )
            if estoque is not None:
                continue
            estoque = Estoque(
                obra_id=obra.id,
                material_id=material.id,
                quantidade=Decimal("100"),
                custo_medio=material.custo_medio,
            )
            session.add(estoque)
            session.flush()

            if obra.codigo in ("OBR-001", "OBR-002") and material.codigo in ("MAT-001", "MAT-002"):
                for tipo, quantidade, valor, documento in [
                    (TipoMovimentacao.ENTRADA, Decimal("10"), material.custo_medio, "NF-001"),
                    (TipoMovimentacao.SAIDA, Decimal("5"), None, "SAIDA-001"),
                ]:
                    session.add(MovimentacaoEstoque(
                        estoque_id=estoque.id,
                        usuario_id=admin.id,
                        tipo=tipo,
                        quantidade=quantidade,
                        valor_unitario=valor,
                        documento=documento,
                        observacao=f"{MARCA_DEMO} movimentação de exemplo",
                    ))
                    estoque.quantidade += (
                        quantidade if tipo == TipoMovimentacao.ENTRADA else -quantidade
                    )
                session.flush()


def _solicitacoes_demo(session, obras, materiais, admin):
    for obra, material, quantidade, justificativa in [
        (obras["OBR-001"], materiais["MAT-001"], Decimal("2"), "Necessário para obra 1"),
        (obras["OBR-002"], materiais["MAT-002"], Decimal("5"), "Reposição de estoque"),
    ]:
        existe = (
            session.query(SolicitacaoMaterial)
            .filter_by(obra_id=obra.id, material_id=material.id, justificativa=justificativa)
            .first()
        )
        if existe is None:
            session.add(SolicitacaoMaterial(
                obra_id=obra.id,
                material_id=material.id,
                usuario_id=admin.id,
                quantidade=quantidade,
                justificativa=justificativa,
            ))
            session.flush()
            print(f"Solicitação demo criada: {obra.codigo} / {material.codigo}")


def _pedido_demo(session, obras, materiais, fornecedores, admin):
    observacao = f"{MARCA_DEMO} pedido de compra de exemplo"
    existe = session.query(PedidoCompra).filter_by(observacao=observacao).first()
    if existe is not None:
        return
    pedido = PedidoCompra(
        fornecedor_id=fornecedores["12345678000101"].id,
        obra_id=obras["OBR-001"].id,
        usuario_id=admin.id,
        status=StatusPedidoCompra.RASCUNHO,
        observacao=observacao,
    )
    session.add(pedido)
    session.flush()
    for material, quantidade in [(materiais["MAT-001"], Decimal("10")),
                                 (materiais["MAT-002"], Decimal("5"))]:
        session.add(ItemPedidoCompra(
            pedido_id=pedido.id,
            material_id=material.id,
            quantidade=quantidade,
            valor_unitario=material.custo_medio,
            quantidade_recebida=Decimal("0"),
        ))
    session.flush()
    print("Pedido demo criado (rascunho).")


def _contagem_demo(session, obras, materiais, admin):
    observacao = f"{MARCA_DEMO} contagem inicial"
    existe = (
        session.query(ContagemInventario)
        .filter_by(obra_id=obras["OBR-001"].id, observacao=observacao)
        .first()
    )
    if existe is not None:
        return
    contagem = ContagemInventario(
        obra_id=obras["OBR-001"].id,
        usuario_id=admin.id,
        status=StatusContagem.ABERTA,
        data_inicio=datetime.now(timezone.utc),
        data_fim=None,
        observacao=observacao,
    )
    session.add(contagem)
    session.flush()
    for material in (materiais["MAT-001"], materiais["MAT-002"]):
        session.add(ItemContagemInventario(
            contagem_id=contagem.id,
            material_id=material.id,
            quantidade_sistema=Decimal("100"),
            quantidade_contada=Decimal("90"),
            diferenca=Decimal("-10"),
        ))
    session.flush()
    print("Contagem demo criada (aberta).")


def _auditorias_demo(session, admin):
    for acao, entidade, entidade_id in [
        ("LOGIN", "Usuario", str(admin.id)),
        ("CRIAR", "Perfil", "1"),
        ("ATUALIZAR", "Material", "1"),
    ]:
        existe = (
            session.query(Auditoria)
            .filter_by(usuario_id=admin.id, acao=acao, entidade=entidade,
                       entidade_id=entidade_id)
            .first()
        )
        if existe is None:
            session.add(Auditoria(
                usuario_id=admin.id,
                acao=acao,
                entidade=entidade,
                entidade_id=entidade_id,
                dados_depois={"origem": MARCA_DEMO},
            ))
            session.flush()


def seed_demo(session, admin) -> None:
    obras = _obras_demo(session)
    categorias, unidades = _categorias_unidades_demo(session)
    fornecedores = _fornecedores_demo(session)
    materiais = _materiais_demo(session, categorias, unidades)
    _estoque_e_movimentacoes_demo(session, obras, materiais, admin)
    _solicitacoes_demo(session, obras, materiais, admin)
    _pedido_demo(session, obras, materiais, fornecedores, admin)
    _contagem_demo(session, obras, materiais, admin)
    _auditorias_demo(session, admin)


# ------------------------------------------------------------
# FUNÇÃO PRINCIPAL
# ------------------------------------------------------------

def run_seed(session=None, demo=None) -> dict:
    """Executa o seed numa única transação; retorna um resumo.

    ``session`` injetável para testes (SQLite temporário). Sem sessão,
    usa o banco configurado e garante as tabelas. ``demo=None`` lê a
    flag ``SEED_DEMO`` do ambiente.
    """
    fechar_sessao = session is None
    if session is None:
        from app.core.database import Base, SessionLocal, engine

        Base.metadata.create_all(bind=engine)
        session = SessionLocal()

    if demo is None:
        demo = env_flag("SEED_DEMO")

    try:
        admin, resultado_admin = garantir_admin(
            session,
            os.getenv("SEED_ADMIN_EMAIL", ""),
            os.getenv("SEED_ADMIN_PASSWORD", "") or None,
            reset_senha=env_flag("SEED_ADMIN_RESET_PASSWORD"),
        )
        if demo:
            print("SEED_DEMO=true: criando dados de demonstração que faltam...")
            seed_demo(session, admin)
        else:
            print("SEED_DEMO desligado: nenhum dado demo será criado.")
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        if fechar_sessao:
            session.close()

    resumo = {"admin": resultado_admin, "demo": bool(demo)}
    print(f"Seed concluído: admin={resultado_admin}, demo={bool(demo)}.")
    return resumo


def main() -> int:
    try:
        run_seed()
    except Exception as exc:
        print(f"Erro durante o seed (nada foi gravado): {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
