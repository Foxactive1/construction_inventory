# app/services/estoque.py
"""Stock ledger service.

Rules (audit pacote 3, items 10, 11 and 17):

- Manual ``entrada`` requires ``valor_unitario > 0`` so the weighted
  average cost is never diluted by a valueless entry. Internal
  entries that carry a known cost (purchase receiving) pass it along;
  inventory adjustments carry the current average cost.
- ``Material.custo_medio`` is derived: after every movement it is the
  quantity-weighted average across the material's estoques.
- Inactive material or non-``ativa`` obra (paralisada/concluida)
  blocks movements with a clear error.
- Transfer is one request (``transferencia_saida`` +
  ``obra_destino_id``) writing both legs atomically at the origin's
  average cost. ``transferencia_entrada``/``ajuste_inventario`` are
  system legs, not direct API input.
- First-entry race: creating the estoque row is savepoint-guarded;
  a unique-conflict loser re-reads the winner's row instead of 500.
"""
from decimal import ROUND_HALF_UP, Decimal
import logging
import time

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.models import (
    Estoque,
    Material,
    MovimentacaoEstoque,
    Obra,
    StatusObra,
    TipoMovimentacao,
    Usuario,
)
from app.schemas import EstoqueCreate, EstoqueUpdate, MovimentacaoEstoqueCreate
from app.services.auditoria import registrar_auditoria
from app.services.base import BaseService
from app.services.exceptions import (
    InsufficientStockError,
    NotFoundError,
    TransactionError,
    ValidationError,
)

logger = logging.getLogger("estoque")

_CENT = Decimal("0.01")


def _quantize(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_CENT, rounding=ROUND_HALF_UP)


class EstoqueService(BaseService[Estoque, EstoqueCreate, EstoqueUpdate]):
    def __init__(self, db: Session):
        super().__init__(Estoque, db)

    def get_by_obra_material(self, obra_id: int, material_id: int) -> Estoque:
        obj = (
            self.db.query(self.model)
            .filter(self.model.obra_id == obra_id, self.model.material_id == material_id)
            .first()
        )
        if not obj:
            raise NotFoundError(
                f"Estoque para obra {obra_id} e material {material_id} não encontrado."
            )
        return obj

    def create(self, data: EstoqueCreate) -> Estoque:
        self._validate_relations(data.obra_id, data.material_id)
        existente = (
            self.db.query(Estoque)
            .filter(Estoque.obra_id == data.obra_id, Estoque.material_id == data.material_id)
            .first()
        )
        if existente:
            raise ValidationError(
                f"Já existe estoque para obra {data.obra_id} e material {data.material_id}. "
                "Use atualização em vez de criação."
            )
        return super().create(data)

    def update(self, id: int, data: EstoqueUpdate) -> Estoque:
        update_data = data.model_dump(exclude_unset=True)
        if "obra_id" in update_data or "material_id" in update_data:
            raise ValidationError(
                "Não é permitido alterar obra_id ou material_id de um estoque existente."
            )
        return super().update(id, data)

    def _validate_relations(self, obra_id: int, material_id: int):
        obra = self.db.query(Obra).filter(Obra.id == obra_id).first()
        if not obra:
            raise NotFoundError(f"Obra com ID {obra_id} não encontrada.")
        material = self.db.query(Material).filter(Material.id == material_id).first()
        if not material:
            raise NotFoundError(f"Material com ID {material_id} não encontrado.")
        return obra, material

    @staticmethod
    def _validate_operavel(obra: Obra, material: Material) -> None:
        if obra.status != StatusObra.ATIVA:
            raise ValidationError(
                f"Obra {obra.codigo} está {obra.status.value}; "
                "movimentações exigem obra ativa."
            )
        if not material.ativo:
            raise ValidationError(f"Material {material.codigo} está inativo.")

    def _validate_usuario(self, usuario_id: int) -> Usuario:
        usuario = self.db.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario or not usuario.ativo:
            raise ValidationError("Usuário responsável pela movimentação inválido ou inativo.")
        return usuario

    def _estoque_locked(self, obra_id: int, material_id: int):
        return (
            self.db.query(Estoque)
            .filter(Estoque.obra_id == obra_id, Estoque.material_id == material_id)
            .populate_existing()
            .with_for_update()
            .first()
        )

    def _get_or_create_estoque(self, obra_id: int, material_id: int) -> Estoque:
        """Locked estoque row, creating it race-safely when missing."""
        estoque = self._estoque_locked(obra_id, material_id)
        if estoque is not None:
            return estoque
        last_exc = None
        for attempt in range(5):
            savepoint = self.db.begin_nested()
            try:
                estoque = Estoque(
                    obra_id=obra_id, material_id=material_id,
                    quantidade=Decimal("0"), custo_medio=Decimal("0"),
                )
                self.db.add(estoque)
                self.db.flush()
                savepoint.commit()
                return estoque
            except (IntegrityError, OperationalError) as exc:
                # Another transaction created the row first (unique
                # obra+material; on SQLite this can surface as a lock
                # error while upgrading the transaction): roll back
                # only this savepoint and take the winner's row under
                # lock instead of failing with 500.
                savepoint.rollback()
                last_exc = exc
                if isinstance(exc, OperationalError) and "locked" not in str(exc).lower():
                    raise
                time.sleep(0.05 * (attempt + 1))
                estoque = self._estoque_locked(obra_id, material_id)
                if estoque is not None:
                    return estoque
        # Cause preserved so movimentar() can retry the whole
        # transaction on a fresh snapshot (SQLite lock case).
        raise TransactionError(
            "Conflito ao criar o saldo de estoque; tente novamente."
        ) from last_exc

    def _sync_material_custo(self, material: Material) -> None:
        """Material.custo_medio = weighted average across its estoques."""
        estoques = (
            self.db.query(Estoque).filter(Estoque.material_id == material.id).all()
        )
        total_qtd = sum((e.quantidade for e in estoques), Decimal("0"))
        if total_qtd > 0:
            total_valor = sum(
                (e.quantidade * (e.custo_medio or Decimal("0")) for e in estoques),
                Decimal("0"),
            )
            material.custo_medio = _quantize(total_valor / total_qtd)
        # total 0: keep the last known average (history), never invent 0-cost.

    @staticmethod
    def _apply_entrada(estoque: Estoque, quantidade: Decimal, valor_unitario) -> None:
        nova_quantidade = estoque.quantidade + quantidade
        if valor_unitario is not None and Decimal(valor_unitario) > 0 and nova_quantidade > 0:
            novo_custo = (
                (estoque.quantidade * (estoque.custo_medio or Decimal("0")))
                + (quantidade * Decimal(valor_unitario))
            ) / nova_quantidade
            estoque.custo_medio = _quantize(novo_custo)
        estoque.quantidade = nova_quantidade

    def movimentar(
        self,
        mov_data: MovimentacaoEstoqueCreate,
        usuario_id: int,
        commit: bool = True,
        exigir_valor_entrada: bool = True,
    ) -> MovimentacaoEstoque:
        # SQLite serializes writers with lock errors instead of row
        # waits; when this call owns the transaction, a locked attempt
        # is safe to retry whole. With commit=False the caller owns the
        # transaction and decides.
        attempts = 5 if commit else 1
        for attempt in range(attempts):
            try:
                return self._movimentar_once(
                    mov_data, usuario_id, commit=commit,
                    exigir_valor_entrada=exigir_valor_entrada,
                )
            except TransactionError as exc:
                chain, seen = [], exc
                while seen is not None:
                    chain.append(str(seen).lower())
                    seen = seen.__cause__
                if not any("locked" in part for part in chain) or attempt == attempts - 1:
                    raise
                self.db.rollback()
                time.sleep(0.05 * (attempt + 1))

    def _movimentar_once(
        self,
        mov_data: MovimentacaoEstoqueCreate,
        usuario_id: int,
        commit: bool = True,
        exigir_valor_entrada: bool = True,
    ) -> MovimentacaoEstoque:
        tipo = mov_data.tipo.value
        if tipo == TipoMovimentacao.TRANSFERENCIA_SAIDA.value:
            return self._transferir(mov_data, usuario_id, commit=commit)
        if tipo not in (TipoMovimentacao.ENTRADA.value, TipoMovimentacao.SAIDA.value):
            raise ValidationError(f"Tipo de movimentação não aceito diretamente: {tipo}.")

        obra, material = self._validate_relations(mov_data.obra_id, mov_data.material_id)
        self._validate_operavel(obra, material)
        self._validate_usuario(usuario_id)
        if tipo == "entrada" and exigir_valor_entrada:
            if mov_data.valor_unitario is None or mov_data.valor_unitario <= 0:
                raise ValidationError(
                    "Entrada exige valor_unitario maior que zero para não diluir o custo médio."
                )

        nested = self.db.begin_nested()
        try:
            if tipo == "entrada":
                estoque = self._get_or_create_estoque(mov_data.obra_id, mov_data.material_id)
                self._apply_entrada(estoque, mov_data.quantidade, mov_data.valor_unitario)
            else:
                estoque = self._estoque_locked(mov_data.obra_id, mov_data.material_id)
                if estoque is None:
                    raise ValidationError("Não é possível dar saída sem estoque existente.")
                if estoque.quantidade < mov_data.quantidade:
                    raise InsufficientStockError(
                        f"Saldo insuficiente: {estoque.quantidade} disponível, "
                        f"{mov_data.quantidade} solicitado."
                    )
                estoque.quantidade -= mov_data.quantidade

            mov = MovimentacaoEstoque(
                estoque_id=estoque.id,
                usuario_id=usuario_id,
                tipo=tipo,
                quantidade=mov_data.quantidade,
                valor_unitario=mov_data.valor_unitario,
                documento=mov_data.documento,
                observacao=mov_data.observacao,
            )
            self.db.add(mov)
            self.db.flush()
            self._sync_material_custo(material)
            registrar_auditoria(
                self.db, entidade="MovimentacaoEstoque", entidade_id=mov.id,
                acao="MOVIMENTAR", usuario_id=usuario_id,
                dados_depois={
                    "estoque_id": estoque.id,
                    "obra_id": mov_data.obra_id,
                    "material_id": mov_data.material_id,
                    "tipo": tipo,
                    "quantidade": str(mov_data.quantidade),
                    "saldo_resultante": str(estoque.quantidade),
                },
            )
            nested.commit()
            if commit:
                self.db.commit()
            self.db.refresh(mov)
            logger.info(
                "Movimentação %s criada: estoque=%s tipo=%s qtd=%s usuario=%s",
                mov.id, estoque.id, tipo, mov_data.quantidade, usuario_id,
            )
            return mov
        except (NotFoundError, InsufficientStockError, ValidationError):
            nested.rollback()
            self.db.rollback()
            raise
        except Exception as exc:
            nested.rollback()
            self.db.rollback()
            logger.exception("Erro interno em movimentar")
            raise TransactionError(
                "Erro interno ao processar movimentação. Contate o suporte."
            ) from exc

    def _transferir(
        self, mov_data: MovimentacaoEstoqueCreate, usuario_id: int, commit: bool = True
    ) -> MovimentacaoEstoque:
        """Both transfer legs in one transaction, at origin average cost."""
        origem, material = self._validate_relations(mov_data.obra_id, mov_data.material_id)
        destino = self.db.query(Obra).filter(Obra.id == mov_data.obra_destino_id).first()
        if destino is None:
            raise NotFoundError(f"Obra de destino {mov_data.obra_destino_id} não encontrada.")
        self._validate_operavel(origem, material)
        self._validate_operavel(destino, material)
        self._validate_usuario(usuario_id)

        nested = self.db.begin_nested()
        try:
            # Lock in obra_id order so opposite transfers cannot deadlock.
            estoques = {
                obra_id: self._estoque_locked(obra_id, mov_data.material_id)
                for obra_id in sorted({mov_data.obra_id, mov_data.obra_destino_id})
            }
            if estoques[mov_data.obra_destino_id] is None:
                estoques[mov_data.obra_destino_id] = self._get_or_create_estoque(
                    mov_data.obra_destino_id, mov_data.material_id
                )
            estoque_origem = estoques[mov_data.obra_id]
            estoque_destino = estoques[mov_data.obra_destino_id]
            if estoque_origem is None or estoque_origem.quantidade < mov_data.quantidade:
                disponivel = estoque_origem.quantidade if estoque_origem else Decimal("0")
                raise InsufficientStockError(
                    f"Saldo insuficiente na origem: {disponivel} disponível, "
                    f"{mov_data.quantidade} solicitado."
                )
            custo = estoque_origem.custo_medio or Decimal("0")
            estoque_origem.quantidade -= mov_data.quantidade
            self._apply_entrada(estoque_destino, mov_data.quantidade, custo)

            valor = custo if custo > 0 else None
            perna_saida = MovimentacaoEstoque(
                estoque_id=estoque_origem.id, usuario_id=usuario_id,
                tipo=TipoMovimentacao.TRANSFERENCIA_SAIDA.value,
                quantidade=mov_data.quantidade, valor_unitario=valor,
                documento=mov_data.documento,
                observacao=mov_data.observacao
                or f"Transferência para a obra {mov_data.obra_destino_id}",
            )
            perna_entrada = MovimentacaoEstoque(
                estoque_id=estoque_destino.id, usuario_id=usuario_id,
                tipo=TipoMovimentacao.TRANSFERENCIA_ENTRADA.value,
                quantidade=mov_data.quantidade, valor_unitario=valor,
                documento=mov_data.documento,
                observacao=mov_data.observacao
                or f"Transferência da obra {mov_data.obra_id}",
            )
            self.db.add_all([perna_saida, perna_entrada])
            self.db.flush()
            self._sync_material_custo(material)
            registrar_auditoria(
                self.db, entidade="MovimentacaoEstoque", entidade_id=perna_saida.id,
                acao="TRANSFERIR", usuario_id=usuario_id,
                dados_depois={
                    "obra_origem_id": mov_data.obra_id,
                    "obra_destino_id": mov_data.obra_destino_id,
                    "material_id": mov_data.material_id,
                    "quantidade": str(mov_data.quantidade),
                    "valor_unitario": str(custo),
                    "movimentacao_entrada_id": perna_entrada.id,
                },
            )
            nested.commit()
            if commit:
                self.db.commit()
            self.db.refresh(perna_saida)
            perna_saida.obra_destino_id = mov_data.obra_destino_id
            return perna_saida
        except (NotFoundError, InsufficientStockError, ValidationError):
            nested.rollback()
            self.db.rollback()
            raise
        except Exception as exc:
            nested.rollback()
            self.db.rollback()
            logger.exception("Erro interno em transferir")
            raise TransactionError(
                "Erro interno ao processar transferência. Contate o suporte."
            ) from exc

    def consultar_saldo(self, obra_id: int, material_id: int) -> Decimal:
        try:
            return self.get_by_obra_material(obra_id, material_id).quantidade
        except NotFoundError:
            logger.warning("Consulta de saldo: estoque inexistente O=%s M=%s", obra_id, material_id)
            return Decimal("0")
