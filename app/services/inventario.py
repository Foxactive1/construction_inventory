# app/services/inventario.py
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.models import (
    ContagemInventario,
    Obra,
    StatusObra,
    Usuario,
    Estoque,
    ItemContagemInventario,
    Material,
    StatusContagem,
    TipoMovimentacao,
)
from app.schemas import (
    ContagemInventarioCreate,
    ContagemInventarioUpdate,
    MovimentacaoEstoqueCreate,
)
from app.services.auditoria import registrar_auditoria, snapshot
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError
from app.services.estoque import EstoqueService

logger = logging.getLogger("inventario")


class ContagemInventarioService(BaseService[ContagemInventario, ContagemInventarioCreate, ContagemInventarioUpdate]):
    def __init__(self, db: Session):
        super().__init__(ContagemInventario, db)

    def create(self, data: ContagemInventarioCreate) -> ContagemInventario:
        """Cria uma contagem validando itens antes de gravar qualquer linha.

        - Material repetido na mesma contagem é rejeitado (o ajuste seria
          aplicado em dobro na aprovação).
        - Material inexistente é rejeitado com erro claro, em vez de
          estourar a FK no commit (500).
        - ``quantidade_sistema``/``diferenca`` gravam o snapshot do saldo
          na criação apenas como registro; o ajuste da aprovação é
          recalculado sobre o saldo atual (ver ``aprovar``).
        """
        self._validate_relations(data.obra_id, data.usuario_id)
        self._validate_itens(data.itens)

        estoque_service = EstoqueService(self.db)
        try:
            contagem = ContagemInventario(**data.model_dump(exclude={"itens"}))
            self.db.add(contagem)
            self.db.flush()

            for item_data in data.itens:
                saldo_real = estoque_service.consultar_saldo(
                    data.obra_id, item_data.material_id
                )
                self.db.add(
                    ItemContagemInventario(
                        contagem_id=contagem.id,
                        material_id=item_data.material_id,
                        quantidade_sistema=saldo_real,
                        quantidade_contada=item_data.quantidade_contada,
                        diferenca=item_data.quantidade_contada - saldo_real,
                    )
                )

            registrar_auditoria(
                self.db, entidade="ContagemInventario", entidade_id=contagem.id,
                acao="CRIAR", usuario_id=data.usuario_id,
                dados_depois=snapshot(contagem),
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem.id} criada com {len(data.itens)} itens.")
        return contagem

    def _validate_itens(self, itens) -> None:
        vistos = set()
        for item_data in itens:
            if item_data.quantidade_contada < 0:
                raise ValidationError("Quantidade contada não pode ser negativa.")
            if item_data.material_id in vistos:
                raise ValidationError(
                    f"Material {item_data.material_id} repetido na contagem. "
                    "Informe cada material uma única vez."
                )
            vistos.add(item_data.material_id)
            material = (
                self.db.query(Material)
                .filter(Material.id == item_data.material_id)
                .first()
            )
            if not material:
                raise NotFoundError(
                    f"Material {item_data.material_id} não encontrado."
                )
            if not material.ativo:
                raise ValidationError(f"Material {material.codigo} está inativo.")

    def _validate_relations(self, obra_id: int, usuario_id: int):
        obra = self.db.query(Obra).filter(Obra.id == obra_id).first()
        if not obra:
            raise NotFoundError(f"Obra {obra_id} não encontrada.")
        if obra.status != StatusObra.ATIVA:
            raise ValidationError(
                f"Obra {obra.codigo} está {obra.status.value}; "
                "contagens exigem obra ativa."
            )
        usuario = self.db.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario or not usuario.ativo:
            raise NotFoundError(f"Usuário ativo {usuario_id} não encontrado.")

    def update(self, id: int, data: ContagemInventarioUpdate) -> ContagemInventario:
        """PUT only while aberta/em_andamento (item 17); the schema
        already restricts the edit to observacao."""
        contagem = self.get(id)
        if contagem.status not in (StatusContagem.ABERTA, StatusContagem.EM_ANDAMENTO):
            raise InvalidStatusTransitionError(
                "Somente contagens abertas ou em andamento podem ser editadas."
            )
        return super().update(id, data)

    def finalizar(self, contagem_id: int) -> ContagemInventario:
        contagem = self.get_for_update(contagem_id)
        if contagem.status not in [StatusContagem.ABERTA, StatusContagem.EM_ANDAMENTO]:
            raise InvalidStatusTransitionError("Contagem não pode ser finalizada.")
        self.db.expire(contagem, ["itens"])
        if not contagem.itens:
            raise ValidationError("Não é possível finalizar uma contagem sem itens.")

        status_anterior = contagem.status
        contagem.status = StatusContagem.FINALIZADA
        contagem.data_fim = datetime.now(timezone.utc)
        registrar_auditoria(
            self.db, entidade="ContagemInventario", entidade_id=contagem.id,
            acao="FINALIZAR", usuario_id=contagem.usuario_id,
            dados_antes={"status": status_anterior.value},
            dados_depois={"status": contagem.status.value},
        )
        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} finalizada.")
        return contagem

    def aprovar(self, contagem_id: int, aprovador_id: int = None) -> ContagemInventario:
        """Aprova uma contagem finalizada ajustando o estoque.

        A linha da contagem é travada (``get_for_update``) antes da
        checagem de status e cada saldo é relido sob lock no momento da
        aprovação: o ajuste é ``quantidade_contada - saldo_atual``, não a
        diferença do snapshot da criação. Movimentações entre a criação e
        a aprovação, portanto, não são desfeitas pelo ajuste. Os campos
        ``quantidade_sistema``/``diferenca`` do item são atualizados para
        o saldo/diferença efetivamente aplicados.
        """
        contagem = self.get_for_update(contagem_id)
        if contagem.status != StatusContagem.FINALIZADA:
            raise InvalidStatusTransitionError("Apenas contagens finalizadas podem ser aprovadas.")
        self.db.expire(contagem, ["itens"])

        estoque_service = EstoqueService(self.db)
        try:
            for item in contagem.itens:
                estoque = (
                    self.db.query(Estoque)
                    .filter(
                        Estoque.obra_id == contagem.obra_id,
                        Estoque.material_id == item.material_id,
                    )
                    .populate_existing()
                    .with_for_update()
                    .first()
                )
                saldo_atual = estoque.quantidade if estoque else Decimal("0")
                diferenca = item.quantidade_contada - saldo_atual
                item.quantidade_sistema = saldo_atual
                item.diferenca = diferenca
                if diferenca == 0:
                    continue
                # Adjustment entries carry the current average cost so
                # they do not dilute it; unknown cost (0) stays valueless
                # internally instead of failing the approval.
                custo_atual = None
                if diferenca > 0:
                    custo = (estoque.custo_medio if estoque else None) or item.material.custo_medio
                    custo_atual = custo if custo and custo > 0 else None
                mov_data = MovimentacaoEstoqueCreate(
                    obra_id=contagem.obra_id,
                    material_id=item.material_id,
                    tipo=(
                        TipoMovimentacao.ENTRADA
                        if diferenca > 0
                        else TipoMovimentacao.SAIDA
                    ),
                    quantidade=abs(diferenca),
                    valor_unitario=custo_atual,
                    observacao=f"Ajuste automático da contagem {contagem_id}",
                )
                estoque_service.movimentar(
                    mov_data, aprovador_id or contagem.usuario_id,
                    commit=False, exigir_valor_entrada=False,
                )

            contagem.status = StatusContagem.APROVADA
            if aprovador_id and hasattr(contagem, "aprovado_por"):
                contagem.aprovado_por = aprovador_id
            registrar_auditoria(
                self.db, entidade="ContagemInventario", entidade_id=contagem.id,
                acao="APROVAR", usuario_id=aprovador_id or contagem.usuario_id,
                dados_antes={"status": StatusContagem.FINALIZADA.value},
                dados_depois={"status": contagem.status.value},
            )
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            if isinstance(e, (NotFoundError, InvalidStatusTransitionError, ValidationError)):
                raise
            logger.error(f"Erro ao aprovar contagem {contagem_id}: {e}")
            raise ValidationError(f"Erro ao aplicar ajuste de estoque: {e}")
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} aprovada por usuário {aprovador_id}.")
        return contagem

    def cancelar(self, contagem_id: int, usuario_id: int = None) -> ContagemInventario:
        contagem = self.get_for_update(contagem_id)
        status_anterior = contagem.status
        if contagem.status in [StatusContagem.APROVADA, StatusContagem.CANCELADA]:
            raise InvalidStatusTransitionError("Contagem já aprovada ou cancelada não pode ser alterada.")

        contagem.status = StatusContagem.CANCELADA
        if usuario_id and hasattr(contagem, "cancelado_por"):
            contagem.cancelado_por = usuario_id

        registrar_auditoria(
            self.db, entidade="ContagemInventario", entidade_id=contagem.id,
            acao="CANCELAR", usuario_id=usuario_id or contagem.usuario_id,
            dados_antes={"status": status_anterior.value},
            dados_depois={"status": contagem.status.value},
        )
        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} cancelada por usuário {usuario_id}.")
        return contagem
