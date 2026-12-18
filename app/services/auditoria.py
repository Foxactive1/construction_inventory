# app/services/auditoria.py
from datetime import datetime, timezone
from sqlalchemy.orm import Session
import logging

from app.models import Auditoria
from app.schemas import AuditoriaCreate
from app.services.base import BaseService
from app.services.exceptions import ValidationError

logger = logging.getLogger("auditoria")


class AuditoriaService(BaseService[Auditoria, AuditoriaCreate, None]):
    """
    Serviço para registro de auditoria.
    CORREÇÃO: Não permite criação manual de logs via API.
    Apenas criação interna através do método registrar().
    """

    def __init__(self, db: Session):
        super().__init__(Auditoria, db)

    def registrar(
        self,
        entidade: str,
        entidade_id: str,
        acao: str,
        usuario_id: int = None,
        dados_anteriores: dict = None,
        dados_novos: dict = None,
        ip_address: str = None,
        user_agent: str = None,
    ) -> Auditoria:
        """
        Registra uma ação de auditoria automaticamente.
        Este é o ÚNICO método que deve criar logs de auditoria.
        
        Args:
            entidade: Nome da entidade afetada (ex: "Usuario", "Estoque")
            entidade_id: ID do registro afetado
            acao: Ação realizada (ex: "CREATE", "UPDATE", "DELETE", "LOGIN")
            usuario_id: ID do usuário que realizou a ação
            dados_anteriores: Dados antes da alteração (para UPDATE/DELETE)
            dados_novos: Dados após a alteração (para CREATE/UPDATE)
            ip_address: IP do cliente
            user_agent: User-Agent do cliente
        
        Returns:
            Auditoria: Registro de auditoria criado
        """
        # Validações
        if not entidade or not entidade.strip():
            raise ValidationError("Entidade é obrigatória para auditoria.")
        if not acao or not acao.strip():
            raise ValidationError("Ação é obrigatória para auditoria.")

        # Sanitiza dados para evitar logs muito grandes
        def sanitizar_dados(dados: dict, max_length: int = 4000) -> str:
            if not dados:
                return None
            import json
            json_str = json.dumps(dados, default=str, ensure_ascii=False)
            if len(json_str) > max_length:
                json_str = json_str[:max_length] + "... [TRUNCADO]"
            return json_str

        registro = Auditoria(
            entidade=entidade.strip(),
            entidade_id=str(entidade_id),
            acao=acao.strip().upper(),
            usuario_id=usuario_id,
            dados_anteriores=sanitizar_dados(dados_anteriores),
            dados_novos=sanitizar_dados(dados_novos),
            ip_address=ip_address,
            user_agent=user_agent,
            created_at=datetime.now(timezone.utc),
        )

        self.db.add(registro)
        self.db.commit()
        self.db.refresh(registro)
        logger.info(f"Auditoria registrada: {entidade}#{entidade_id} - {acao}")
        return registro

    def list_by_entidade(
        self, entidade: str, entidade_id: str = None, skip: int = 0, limit: int = 100
    ):
        """
        Lista auditorias por entidade.
        CORREÇÃO: Ordena por data decrescente.
        """
        query = self.db.query(self.model).filter(self.model.entidade == entidade)
        if entidade_id:
            query = query.filter(self.model.entidade_id == entidade_id)
        return (
            query.order_by(self.model.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    # SOBRESCREVE create do BaseService para BLOQUEAR criação manual
    def create(self, data) -> None:
        """
        BLOQUEADO: Não é permitido criar logs de auditoria manualmente.
        Use o método registrar() internamente.
        """
        raise ValidationError(
            "Criação manual de logs de auditoria não permitida. "
            "Use o método registrar() do serviço."
        )

    # SOBRESCREVE update do BaseService para BLOQUEAR alteração
    def update(self, id: int, data) -> None:
        """BLOQUEADO: Logs de auditoria não podem ser alterados."""
        raise ValidationError("Logs de auditoria são imutáveis.")

    # SOBRESCREVE delete do BaseService para BLOQUEAR remoção
    def delete(self, id: int) -> None:
        """BLOQUEADO: Logs de auditoria não podem ser removidos."""
        raise ValidationError("Logs de auditoria são imutáveis e não podem ser removidos.")
