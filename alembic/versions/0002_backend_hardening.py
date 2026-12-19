"""Backend hardening: FK ondelete, business checks, uniques, indexes.

Revision ID: 0002_backend_hardening
Revises: 0001_baseline

Audit pacote 3, items 12, 14 and 17:

- ``ativo`` soft-delete column on categorias_material/unidades_medida.
- FK ``ondelete``: CASCADE for compositions (itens, movimentacoes,
  obras_usuarios), SET NULL where the row survives its parent
  (responsavel, aprovado_por, auditoria.usuario, pedido.obra),
  RESTRICT elsewhere.
- Business checks (valor >= 0, recebida <= quantidade,
  estoque_minimo <= estoque_maximo ou maximo=0, data_fim >= data_inicio),
  unique itens per pedido/contagem, status NOT NULL, FK indexes.

Idempotent by introspection, because the 0001 baseline is
``create_all(checkfirst=True)`` over the *current* models: a fresh
database already has the target schema when 0002 runs, while the
existing production database (created by the old models) does not.
Freezing 0001 into explicit old-schema DDL was evaluated and rejected:
it would duplicate the whole schema definition (16 tables + Postgres
enum types) with real divergence risk, while create_all + this
introspective 0002 covers fresh and existing databases alike. The
trade-off: 0002's SQLite path recreates tables from the current
metadata, so future model changes must ship their own migration
instead of relying on 0002 re-running (it only runs once per database).

If existing rows violate a new check/unique (e.g. duplicated pedido
items), the migration fails loudly and rolls back: fix the data, then
re-run. Status NULLs are backfilled with the initial status first.
"""
import sqlalchemy as sa
from alembic import op

from app.models import Base
import app.models  # noqa: F401 — register target metadata

revision = "0002_backend_hardening"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None

# table -> {column: (referenced_table, referenced_column, ondelete)}
FK_ONDELETE = {
    "auditorias": {"usuario_id": ("usuarios", "id", "SET NULL")},
    "estoques": {
        "obra_id": ("obras", "id", "RESTRICT"),
        "material_id": ("materiais", "id", "RESTRICT"),
    },
    "movimentacoes_estoque": {
        "estoque_id": ("estoques", "id", "CASCADE"),
        "usuario_id": ("usuarios", "id", "RESTRICT"),
    },
    "contagens_inventario": {
        "obra_id": ("obras", "id", "RESTRICT"),
        "usuario_id": ("usuarios", "id", "RESTRICT"),
    },
    "itens_contagem_inventario": {
        "contagem_id": ("contagens_inventario", "id", "CASCADE"),
        "material_id": ("materiais", "id", "RESTRICT"),
    },
    "materiais": {
        "categoria_id": ("categorias_material", "id", "RESTRICT"),
        "unidade_id": ("unidades_medida", "id", "RESTRICT"),
    },
    "obras": {"responsavel_id": ("usuarios", "id", "SET NULL")},
    "pedidos_compra": {
        "fornecedor_id": ("fornecedores", "id", "RESTRICT"),
        "obra_id": ("obras", "id", "SET NULL"),
        "usuario_id": ("usuarios", "id", "RESTRICT"),
    },
    "itens_pedido_compra": {
        "pedido_id": ("pedidos_compra", "id", "CASCADE"),
        "material_id": ("materiais", "id", "RESTRICT"),
    },
    "solicitacoes_material": {
        "obra_id": ("obras", "id", "RESTRICT"),
        "usuario_id": ("usuarios", "id", "RESTRICT"),
        "material_id": ("materiais", "id", "RESTRICT"),
        "aprovado_por": ("usuarios", "id", "SET NULL"),
    },
    "usuarios": {"perfil_id": ("perfis", "id", "RESTRICT")},
    "obras_usuarios": {
        "obra_id": ("obras", "id", "CASCADE"),
        "usuario_id": ("usuarios", "id", "CASCADE"),
    },
}

CHECKS = {
    "materiais": [
        ("ck_material_minimo_maximo", "estoque_maximo = 0 OR estoque_minimo <= estoque_maximo"),
    ],
    "movimentacoes_estoque": [
        ("ck_mov_valor_positivo", "valor_unitario IS NULL OR valor_unitario >= 0"),
    ],
    "itens_pedido_compra": [
        ("ck_item_valor_positivo", "valor_unitario >= 0"),
        ("ck_item_recebida_limite", "quantidade_recebida <= quantidade"),
    ],
    "contagens_inventario": [
        ("ck_contagem_datas", "data_fim IS NULL OR data_fim >= data_inicio"),
    ],
}

UNIQUES = {
    "itens_pedido_compra": [("uq_item_pedido_material", ["pedido_id", "material_id"])],
    "itens_contagem_inventario": [("uq_item_contagem_material", ["contagem_id", "material_id"])],
}

# table -> (column, backfill value for NULLs)
STATUS_NOT_NULL = {
    "obras": ("status", "ativa"),
    "pedidos_compra": ("status", "rascunho"),
    "solicitacoes_material": ("status", "pendente"),
    "contagens_inventario": ("status", "aberta"),
}

ATIVO_TABLES = ("categorias_material", "unidades_medida")

INDEXES = [
    ("ix_auditorias_usuario_id", "auditorias", ["usuario_id"]),
    ("ix_movimentacoes_estoque_usuario_id", "movimentacoes_estoque", ["usuario_id"]),
    ("ix_contagens_inventario_obra_id", "contagens_inventario", ["obra_id"]),
    ("ix_contagens_inventario_usuario_id", "contagens_inventario", ["usuario_id"]),
    ("ix_itens_contagem_inventario_material_id", "itens_contagem_inventario", ["material_id"]),
    ("ix_materiais_categoria_id", "materiais", ["categoria_id"]),
    ("ix_materiais_unidade_id", "materiais", ["unidade_id"]),
    ("ix_obras_responsavel_id", "obras", ["responsavel_id"]),
    ("ix_pedidos_compra_fornecedor_id", "pedidos_compra", ["fornecedor_id"]),
    ("ix_pedidos_compra_obra_id", "pedidos_compra", ["obra_id"]),
    ("ix_pedidos_compra_usuario_id", "pedidos_compra", ["usuario_id"]),
    ("ix_itens_pedido_compra_material_id", "itens_pedido_compra", ["material_id"]),
    ("ix_solicitacoes_material_obra_id", "solicitacoes_material", ["obra_id"]),
    ("ix_solicitacoes_material_usuario_id", "solicitacoes_material", ["usuario_id"]),
    ("ix_solicitacoes_material_material_id", "solicitacoes_material", ["material_id"]),
    ("ix_solicitacoes_material_aprovado_por", "solicitacoes_material", ["aprovado_por"]),
    ("ix_usuarios_perfil_id", "usuarios", ["perfil_id"]),
    ("ix_obras_usuarios_usuario_id", "obras_usuarios", ["usuario_id"]),
]


def _inspector():
    return sa.inspect(op.get_bind())


def _tables(inspector):
    return set(inspector.get_table_names())


def _columns(inspector, table):
    return {col["name"]: col for col in inspector.get_columns(table)}


def _fk_ondelete(inspector, table, column):
    for fk in inspector.get_foreign_keys(table):
        if fk["constrained_columns"] == [column]:
            return (fk.get("options") or {}).get("ondelete"), fk.get("name")
    return None, None


def _constraint_names(inspector, table):
    names = {c["name"] for c in inspector.get_check_constraints(table)}
    names |= {c["name"] for c in inspector.get_unique_constraints(table)}
    return names


def _needs_recreate_sqlite(inspector, table):
    """True when the live SQLite table differs from the target schema."""
    columns = _columns(inspector, table)
    if table in ATIVO_TABLES and "ativo" not in columns:
        return True
    for column, (_ref_table, _ref_col, ondelete) in FK_ONDELETE.get(table, {}).items():
        current, _name = _fk_ondelete(inspector, table, column)
        if (current or "").upper() != ondelete:
            return True
    existing = _constraint_names(inspector, table)
    for name, _sql in CHECKS.get(table, []):
        if name not in existing:
            return True
    for name, _cols in UNIQUES.get(table, []):
        if name not in existing:
            return True
    if table in STATUS_NOT_NULL:
        column, _default = STATUS_NOT_NULL[table]
        if columns.get(column, {}).get("nullable", True):
            return True
    return False


def _backfill_timestamps(bind, inspector):
    """Target NOT NULL timestamp columns: legacy NULLs get now()."""
    tables = _tables(inspector)
    for table in tables:
        columns = _columns(inspector, table)
        for column in ("created_at", "updated_at", "data_pedido", "data_inicio"):
            if column in columns:
                bind.execute(sa.text(
                    f"UPDATE {table} SET {column} = CURRENT_TIMESTAMP "
                    f"WHERE {column} IS NULL"
                ))


def _backfill_status(bind, inspector):
    # SQLAlchemy Enum without values_callable stores member NAMES as
    # PostgreSQL enum labels (ATIVA), while SQLite stores values (ativa).
    postgres = bind.dialect.name == "postgresql"
    tables = _tables(inspector)
    for table, (column, default) in STATUS_NOT_NULL.items():
        if table in tables:
            bind.execute(
                sa.text(f"UPDATE {table} SET {column} = :default WHERE {column} IS NULL"),
                {"default": default.upper() if postgres else default},
            )


def _upgrade_sqlite(bind):
    inspector = _inspector()
    tables = _tables(inspector)
    _backfill_status(bind, inspector)
    _backfill_timestamps(bind, inspector)
    # New columns first: batch recreate copies column-by-column and
    # cannot invent a source column that does not exist yet.
    for table in ATIVO_TABLES:
        if table in tables and "ativo" not in _columns(inspector, table):
            op.add_column(
                table,
                sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
            )
    target_tables = set(FK_ONDELETE) | set(CHECKS) | set(UNIQUES) | set(STATUS_NOT_NULL) | set(ATIVO_TABLES)
    for table in sorted(target_tables & tables):
        if _needs_recreate_sqlite(inspector, table):
            # Recreate from the target metadata: new FK ondelete,
            # checks, uniques, NOT NULL and ativo land together and
            # existing rows are copied across.
            with op.batch_alter_table(
                table, copy_from=Base.metadata.tables[table], recreate="always"
            ):
                pass
    _create_indexes(bind)


def _upgrade_postgres(bind):
    inspector = _inspector()
    tables = _tables(inspector)
    _backfill_status(bind, inspector)
    _backfill_timestamps(bind, inspector)
    for table in ATIVO_TABLES:
        if table in tables and "ativo" not in _columns(inspector, table):
            op.add_column(
                table,
                sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
            )
    for table, columns in FK_ONDELETE.items():
        if table not in tables:
            continue
        for column, (ref_table, ref_column, ondelete) in columns.items():
            current, name = _fk_ondelete(inspector, table, column)
            if (current or "").upper() == ondelete:
                continue
            if name:
                op.drop_constraint(name, table, type_="foreignkey")
            op.create_foreign_key(
                f"fk_{table}_{column}", table, ref_table, [column], [ref_column],
                ondelete=ondelete,
            )
    for table, checks in CHECKS.items():
        if table not in tables:
            continue
        existing = _constraint_names(inspector, table)
        for name, sql in checks:
            if name not in existing:
                op.create_check_constraint(name, table, sql)
    for table, uniques in UNIQUES.items():
        if table not in tables:
            continue
        existing = _constraint_names(inspector, table)
        for name, cols in uniques:
            if name not in existing:
                op.create_unique_constraint(name, table, cols)
    for table, (column, _default) in STATUS_NOT_NULL.items():
        if table in tables and _columns(inspector, table).get(column, {}).get("nullable", True):
            op.alter_column(table, column, nullable=False)
    _create_indexes(bind)


def _create_indexes(bind):
    inspector = _inspector()
    tables = _tables(inspector)
    for name, table, cols in INDEXES:
        if table not in tables:
            continue
        existing = {idx["name"] for idx in inspector.get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, cols)


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        _upgrade_sqlite(bind)
    else:
        _upgrade_postgres(bind)


def downgrade():
    """Best-effort reversal.

    Drops the added checks/uniques/indexes and the ativo columns.
    FK ondelete and status NOT NULL are intentionally retained: they
    only restrict destructive operations, and reverting them on SQLite
    would need another table recreation for no safety gain.
    """
    bind = op.get_bind()
    inspector = _inspector()
    tables = _tables(inspector)
    for name, table, _cols in INDEXES:
        if table in tables and name in {i["name"] for i in inspector.get_indexes(table)}:
            op.drop_index(name, table_name=table)
    for table, checks in CHECKS.items():
        if table not in tables:
            continue
        existing = _constraint_names(inspector, table)
        for name, _sql in checks:
            if name in existing:
                if bind.dialect.name == "sqlite":
                    with op.batch_alter_table(table) as batch:
                        batch.drop_constraint(name, type_="check")
                else:
                    op.drop_constraint(name, table, type_="check")
    for table, uniques in UNIQUES.items():
        if table not in tables:
            continue
        existing = _constraint_names(inspector, table)
        for name, _cols in uniques:
            if name in existing:
                if bind.dialect.name == "sqlite":
                    with op.batch_alter_table(table) as batch:
                        batch.drop_constraint(name, type_="unique")
                else:
                    op.drop_constraint(name, table, type_="unique")
    for table in ATIVO_TABLES:
        if table in tables and "ativo" in _columns(inspector, table):
            if bind.dialect.name == "sqlite":
                with op.batch_alter_table(table) as batch:
                    batch.drop_column("ativo")
            else:
                op.drop_column(table, "ativo")
