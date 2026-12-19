# app/services/solicitacao.py
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.core.roles import GERENTE_LEVEL, role_level
from app.models import Material, Obra, SolicitacaoMaterial, StatusObra, StatusSolicitacao, Usuario, TipoMovimentacao
from app.schemas import SolicitacaoMaterialCreate, SolicitacaoMaterialUpdate, MovimentacaoEstoqueCreate
from app.services.auditoria import registrar_auditoria
from app.services.base import BaseService
from app.services.exceptions import (
    NotFoundError, InvalidStatusTransitionError, ValidationError, InsufficientStockError
)
from app.services.estoque import EstoqueService

logger = logging.getLogger("solicitacao")


class SolicitacaoService(BaseService[SolicitacaoMaterial, SolicitacaoMaterialCreate, SolicitacaoMaterialUpdate]):
    def __init__(self, db: Session):
        super().__init__(SolicitacaoMaterial, db)

    def create(self, data: SolicitacaoMaterialCreate) -> SolicitacaoMaterial:
        """
        Cria uma nova solicitação.
        CORREÇÕES:
        - Valida quantidade positiva
        - Verifica duplicidade (mesmo usuário, obra, material pendente)
        """
        if data.quantidade <= 0:
            raise ValidationError("Quantidade deve ser maior que zero.")

        self._validate_relations(data.obra_id, data.material_id, data.usuario_id)

        if data.aprovado_por:
            self._validate_usuario(data.aprovado_por)

        # CORREÇÃO: Verifica se já existe solicitação pendente para mesma obra+material
        existente = (
            self.db.query(SolicitacaoMaterial)
            .filter(
                SolicitacaoMaterial.obra_id == data.obra_id,
                SolicitacaoMaterial.material_id == data.material_id,
                SolicitacaoMaterial.usuario_id == data.usuario_id,
                SolicitacaoMaterial.status == StatusSolicitacao.PENDENTE,
            )
            .first()
        )
        if existente:
            raise ValidationError(
                f"Já existe solicitação pendente (ID {existente.id}) para este material nesta obra."
            )

        return super().create(data)

    def _validate_relations(self, obra_id: int, material_id: int, usuario_id: int):
        obra = self.db.query(Obra).filter(Obra.id == obra_id).first()
        if not obra:
            raise NotFoundError(f"Obra {obra_id} não encontrada.")
        if obra.status != StatusObra.ATIVA:
            raise ValidationError(
                f"Obra {obra.codigo} está {obra.status.value}; "
                "solicitações exigem obra ativa."
            )
        material = self.db.query(Material).filter(Material.id == material_id).first()
        if not material:
            raise NotFoundError(f"Material {material_id} não encontrado.")
        if not material.ativo:
            raise ValidationError(f"Material {material.codigo} está inativo.")
        usuario = self.db.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario or not usuario.ativo:
            raise NotFoundError(f"Usuário ativo {usuario_id} não encontrado.")

    def update(self, id: int, data: SolicitacaoMaterialUpdate) -> SolicitacaoMaterial:
        """Generic edit cannot bypass the flow (item 8): only
        quantidade/justificativa (schema-enforced), only while pendente."""
        sol = self.get(id)
        if sol.status != StatusSolicitacao.PENDENTE:
            raise InvalidStatusTransitionError(
                "Somente solicitações pendentes podem ser editadas."
            )
        return super().update(id, data)

    def _validate_usuario(self, usuario_id: int):
        from app.models import Usuario
        if not self.db.query(Usuario).filter(Usuario.id == usuario_id).first():
            raise NotFoundError(f"Usuário {usuario_id} não encontrado.")

    def aprovar(self, solicitacao_id: int, aprovador_id: int) -> SolicitacaoMaterial:
        """
        Aprova uma solicitação pendente.
        CORREÇÃO: Verifica se o aprovador tem permissão (perfil gerente+).
        """
        sol = self.get_for_update(solicitacao_id)
        if sol.status != StatusSolicitacao.PENDENTE:
            raise InvalidStatusTransitionError("Solicitação não está pendente.")

        aprovador = self.db.query(Usuario).filter(Usuario.id == aprovador_id).first()
        if not aprovador:
            raise NotFoundError(f"Aprovador {aprovador_id} não encontrado.")

        if role_level(aprovador) < GERENTE_LEVEL:
            raise ValidationError("Apenas gerentes ou administradores podem aprovar solicitações.")

        sol.status = StatusSolicitacao.APROVADA
        sol.aprovado_por = aprovador_id
        registrar_auditoria(
            self.db, entidade="SolicitacaoMaterial", entidade_id=sol.id,
            acao="APROVAR", usuario_id=aprovador_id,
            dados_antes={"status": StatusSolicitacao.PENDENTE.value},
            dados_depois={"status": sol.status.value, "aprovado_por": aprovador_id},
        )
        self.db.commit()
        self.db.refresh(sol)
        logger.info(f"Solicitação {solicitacao_id} aprovada por usuário {aprovador_id}")
        return sol

    def recusar(self, solicitacao_id: int, aprovador_id: int) -> SolicitacaoMaterial:
        """
        Recusa uma solicitação pendente.
        CORREÇÃO: Verifica permissão do aprovador.
        """
        sol = self.get_for_update(solicitacao_id)
        if sol.status != StatusSolicitacao.PENDENTE:
            raise InvalidStatusTransitionError("Solicitação não está pendente.")

        aprovador = self.db.query(Usuario).filter(Usuario.id == aprovador_id).first()
        if not aprovador:
            raise NotFoundError(f"Aprovador {aprovador_id} não encontrado.")

        if role_level(aprovador) < GERENTE_LEVEL:
            raise ValidationError("Apenas gerentes ou administradores podem recusar solicitações.")

        sol.status = StatusSolicitacao.RECUSADA
        sol.aprovado_por = aprovador_id
        registrar_auditoria(
            self.db, entidade="SolicitacaoMaterial", entidade_id=sol.id,
            acao="RECUSAR", usuario_id=aprovador_id,
            dados_antes={"status": StatusSolicitacao.PENDENTE.value},
            dados_depois={"status": sol.status.value, "aprovado_por": aprovador_id},
        )
        self.db.commit()
        self.db.refresh(sol)
        logger.info(f"Solicitação {solicitacao_id} recusada por usuário {aprovador_id}")
        return sol

    def atender(self, solicitacao_id: int, atendente_id: int = None) -> SolicitacaoMaterial:
        """
        Marca como atendida (após retirada do material).
        CORREÇÕES:
        - Recebe atendente_id para auditoria
        - Verifica se há estoque suficiente
        - Cria movimentação de saída no estoque
        """
        sol = self.get_for_update(solicitacao_id)
        if sol.status != StatusSolicitacao.APROVADA:
            raise InvalidStatusTransitionError("Solicitação precisa estar aprovada.")

        # CORREÇÃO: Verifica estoque antes de atender
        estoque_service = EstoqueService(self.db)
        try:
            saldo = estoque_service.consultar_saldo(sol.obra_id, sol.material_id)
            if saldo < sol.quantidade:
                raise InsufficientStockError(
                    f"Estoque insuficiente para atender. "
                    f"Disponível: {saldo}, Solicitado: {sol.quantidade}"
                )
        except NotFoundError:
            raise InsufficientStockError(
                f"Não há estoque para o material {sol.material_id} na obra {sol.obra_id}."
            )

        # Deduct requested quantity through the stock ledger before closing the request.
        movement = MovimentacaoEstoqueCreate(
            obra_id=sol.obra_id,
            material_id=sol.material_id,
            tipo=TipoMovimentacao.SAIDA,
            quantidade=sol.quantidade,
            observacao=f"Atendimento da solicitação {solicitacao_id}",
        )
        estoque_service.movimentar(movement, atendente_id or sol.usuario_id, commit=False)
        sol.status = StatusSolicitacao.ATENDIDA
        registrar_auditoria(
            self.db, entidade="SolicitacaoMaterial", entidade_id=sol.id,
            acao="ATENDER", usuario_id=atendente_id or sol.usuario_id,
            dados_antes={"status": StatusSolicitacao.APROVADA.value},
            dados_depois={"status": sol.status.value, "quantidade": str(sol.quantidade)},
        )
        self.db.commit()
        self.db.refresh(sol)
        logger.info(
            f"Solicitação {solicitacao_id} atendida. "
            f"Atendente={atendente_id}, Qtd={sol.quantidade}"
        )
        return sol

    def list_by_status(self, status: StatusSolicitacao, skip: int = 0, limit: int = 100):
        return (
            self.db.query(self.model)
            .filter(self.model.status == status)
            .order_by(self.model.id.desc())
            .offset(max(int(skip), 0))
            .limit(min(max(int(limit), 1), 1000))
            .all()
        )
