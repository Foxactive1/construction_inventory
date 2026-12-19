# app/services/estoque.py
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.models import (
    Estoque,
    MovimentacaoEstoque,
    TipoMovimentacao,
    Material,
    Obra,
    Usuario,
)
from app.schemas import EstoqueCreate, EstoqueUpdate, MovimentacaoEstoqueCreate
from app.services.auditoria import registrar_auditoria
from app.services.base import BaseService
from app.services.exceptions import (
    NotFoundError, InsufficientStockError, ValidationError, TransactionError
)

logger = logging.getLogger("estoque")


class EstoqueService(BaseService[Estoque, EstoqueCreate, EstoqueUpdate]):
    def __init__(self, db: Session):
        super().__init__(Estoque, db)

    def get_by_obra_material(self, obra_id: int, material_id: int) -> Estoque:
        obj = (
            self.db.query(self.model)
            .filter(
                self.model.obra_id == obra_id,
                self.model.material_id == material_id,
            )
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
            .filter(
                Estoque.obra_id == data.obra_id,
                Estoque.material_id == data.material_id,
            )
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

    def movimentar(
        self, mov_data: MovimentacaoEstoqueCreate, usuario_id: int, commit: bool = True
    ) -> MovimentacaoEstoque:
        self._validate_relations(mov_data.obra_id, mov_data.material_id)
        usuario = self.db.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario or not usuario.ativo:
            raise ValidationError("Usuário responsável pela movimentação inválido ou inativo.")

        nested = self.db.begin_nested()
        try:
            estoque = (
                self.db.query(Estoque)
                .filter(
                    Estoque.obra_id == mov_data.obra_id,
                    Estoque.material_id == mov_data.material_id,
                )
                # Effective on PostgreSQL; SQLite serializes writes at database level.
                .with_for_update()
                .first()
            )

            if not estoque:
                if mov_data.tipo.value not in [
                    "entrada",
                    "transferencia_entrada",
                    "ajuste_inventario",
                ]:
                    raise ValidationError(
                        "Não é possível dar saída sem estoque existente."
                    )
                estoque = Estoque(
                    obra_id=mov_data.obra_id,
                    material_id=mov_data.material_id,
                    quantidade=Decimal("0"),
                    custo_medio=Decimal("0"),
                )
                self.db.add(estoque)
                self.db.flush()

            if mov_data.tipo.value in ["saida", "transferencia_saida"]:
                if estoque.quantidade < mov_data.quantidade:
                    raise InsufficientStockError(
                        f"Saldo insuficiente: {estoque.quantidade} disponível, "
                        f"{mov_data.quantidade} solicitado."
                    )

            if mov_data.tipo.value in [
                "entrada",
                "transferencia_entrada",
                "ajuste_inventario",
            ]:
                nova_quantidade = estoque.quantidade + mov_data.quantidade
                if mov_data.valor_unitario is not None and nova_quantidade > 0:
                    custo_medio_atual = estoque.custo_medio or Decimal("0")
                    novo_custo = (
                        (estoque.quantidade * custo_medio_atual)
                        + (mov_data.quantidade * mov_data.valor_unitario)
                    ) / nova_quantidade
                    estoque.custo_medio = novo_custo
                estoque.quantidade = nova_quantidade
            else:
                estoque.quantidade -= mov_data.quantidade

            mov = MovimentacaoEstoque(
                estoque_id=estoque.id,
                usuario_id=usuario_id,
                tipo=mov_data.tipo.value,
                quantidade=mov_data.quantidade,
                valor_unitario=mov_data.valor_unitario,
                documento=mov_data.documento,
                observacao=mov_data.observacao,
            )
            self.db.add(mov)
            self.db.flush()
            registrar_auditoria(
                self.db, entidade="MovimentacaoEstoque", entidade_id=mov.id,
                acao="MOVIMENTAR", usuario_id=usuario_id,
                dados_depois={
                    "estoque_id": estoque.id,
                    "obra_id": mov_data.obra_id,
                    "material_id": mov_data.material_id,
                    "tipo": mov_data.tipo.value,
                    "quantidade": str(mov_data.quantidade),
                    "saldo_resultante": str(estoque.quantidade),
                },
            )

            nested.commit()
            if commit:
                self.db.commit()
            self.db.refresh(mov)

            logger.info(
                f"Movimentação {mov.id} criada: estoque={estoque.id}, "
                f"tipo={mov_data.tipo.value}, qtd={mov_data.quantidade}, "
                f"usuario={usuario_id}"
            )
            return mov

        except (NotFoundError, InsufficientStockError, ValidationError) as e:
            nested.rollback()
            self.db.rollback()
            raise e
        except Exception as e:
            nested.rollback()
            self.db.rollback()
            logger.error(
                f"Erro interno em movimentar: {type(e).__name__}",
                exc_info=True
            )
            raise TransactionError(
                "Erro interno ao processar movimentação. Contate o suporte."
            )

    def consultar_saldo(self, obra_id: int, material_id: int) -> Decimal:
        try:
            estoque = self.get_by_obra_material(obra_id, material_id)
            return estoque.quantidade
        except NotFoundError:
            logger.warning(f"Consulta de saldo: estoque inexistente O={obra_id} M={material_id}")
            return Decimal("0")