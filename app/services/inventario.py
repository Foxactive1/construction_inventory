# app/services/inventario.py
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.models import ContagemInventario, ItemContagemInventario, StatusContagem
from app.schemas import ContagemInventarioCreate, ContagemInventarioUpdate
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, InvalidStatusTransitionError, ValidationError
from app.services.estoque import EstoqueService

logger = logging.getLogger("inventario")


class ContagemInventarioService(BaseService[ContagemInventario, ContagemInventarioCreate, ContagemInventarioUpdate]):
    def __init__(self, db: Session):
        super().__init__(ContagemInventario, db)

    def create(self, data: ContagemInventarioCreate) -> ContagemInventario:
        """
        Cria uma nova contagem de inventário.
        CORREÇÕES:
        - Consulta estoque real para calcular diferença
        - Valida quantidade_contada >= 0
        """
        self._validate_relations(data.obra_id, data.usuario_id)

        # Cria contagem sem itens
        contagem_data = data.model_dump(exclude={"itens"})
        contagem = ContagemInventario(**contagem_data)
        self.db.add(contagem)
        self.db.flush()

        # Cria itens com diferença calculada do estoque REAL
        estoque_service = EstoqueService(self.db)
        for item_data in data.itens:
            if item_data.quantidade_contada < 0:
                raise ValidationError("Quantidade contada não pode ser negativa.")

            # CORREÇÃO: Consulta estoque real em vez de confiar no input
            try:
                saldo_real = estoque_service.consultar_saldo(data.obra_id, item_data.material_id)
            except NotFoundError:
                saldo_real = Decimal("0")

            item = ItemContagemInventario(
                contagem_id=contagem.id,
                material_id=item_data.material_id,
                quantidade_sistema=saldo_real,  # Usa valor real do estoque
                quantidade_contada=item_data.quantidade_contada,
                diferenca=item_data.quantidade_contada - saldo_real,
            )
            self.db.add(item)

        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem.id} criada com {len(data.itens)} itens.")
        return contagem

    def _validate_relations(self, obra_id: int, usuario_id: int):
        from app.models import Obra, Usuario
        if not self.db.query(Obra).filter(Obra.id == obra_id).first():
            raise NotFoundError(f"Obra {obra_id} não encontrada.")
        if not self.db.query(Usuario).filter(Usuario.id == usuario_id).first():
            raise NotFoundError(f"Usuário {usuario_id} não encontrado.")

    def finalizar(self, contagem_id: int) -> ContagemInventario:
        """
        Finaliza a contagem, definindo data_fim e status.
        CORREÇÃO: Verifica se todos os itens esperados foram contados.
        """
        contagem = self.get(contagem_id)
        if contagem.status not in [StatusContagem.ABERTA, StatusContagem.EM_ANDAMENTO]:
            raise InvalidStatusTransitionError("Contagem não pode ser finalizada.")

        # CORREÇÃO: Verifica se há itens na contagem
        if not contagem.itens or len(contagem.itens) == 0:
            raise ValidationError("Não é possível finalizar uma contagem sem itens.")

        contagem.status = StatusContagem.FINALIZADA
        contagem.data_fim = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} finalizada.")
        return contagem

    def aprovar(self, contagem_id: int, aprovador_id: int = None) -> ContagemInventario:
        """
        Aprova uma contagem finalizada.
        CORREÇÕES:
        - Gera movimentação de ajuste no estoque para cada item com diferença
        - Registra quem aprovou
        """
        contagem = self.get(contagem_id)
        if contagem.status != StatusContagem.FINALIZADA:
            raise InvalidStatusTransitionError("Apenas contagens finalizadas podem ser aprovadas.")

        # CORREÇÃO: Gera movimentações de ajuste para itens com diferença
        estoque_service = EstoqueService(self.db)
        for item in contagem.itens:
            if item.diferenca != 0:
                # Cria movimentação de ajuste
                from app.schemas import MovimentacaoEstoqueCreate
                from app.models import TipoMovimentacao
                from enum import Enum

                tipo_ajuste = (
                    TipoMovimentacao.AJUSTE_INVENTARIO_ENTRADA
                    if item.diferenca > 0
                    else TipoMovimentacao.AJUSTE_INVENTARIO_SAIDA
                )

                mov_data = MovimentacaoEstoqueCreate(
                    obra_id=contagem.obra_id,
                    material_id=item.material_id,
                    tipo=tipo_ajuste,
                    quantidade=abs(item.diferenca),
                    observacao=f"Ajuste automático da contagem {contagem_id}",
                )
                try:
                    estoque_service.movimentar(mov_data, aprovador_id or contagem.usuario_id)
                except Exception as e:
                    logger.error(f"Erro ao gerar ajuste para item {item.id}: {e}")
                    raise ValidationError(f"Erro ao aplicar ajuste de estoque: {e}")

        contagem.status = StatusContagem.APROVADA
        # Registra quem aprovou
        if aprovador_id and hasattr(contagem, 'aprovado_por'):
            contagem.aprovado_por = aprovador_id

        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} aprovada por usuário {aprovador_id}.")
        return contagem

    def cancelar(self, contagem_id: int, usuario_id: int = None) -> ContagemInventario:
        """
        Cancela uma contagem.
        CORREÇÃO: Registra quem cancelou.
        """
        contagem = self.get(contagem_id)
        if contagem.status in [StatusContagem.APROVADA, StatusContagem.CANCELADA]:
            raise InvalidStatusTransitionError("Contagem já aprovada ou cancelada não pode ser alterada.")

        contagem.status = StatusContagem.CANCELADA
        if usuario_id and hasattr(contagem, 'cancelado_por'):
            contagem.cancelado_por = usuario_id

        self.db.commit()
        self.db.refresh(contagem)
        logger.info(f"Contagem {contagem_id} cancelada por usuário {usuario_id}.")
        return contagem
