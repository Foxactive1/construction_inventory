# app/services/obra.py
from sqlalchemy.orm import Session
from app.models import Obra, Usuario
from app.schemas import ObraCreate, ObraUpdate
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError


class ObraService(BaseService[Obra, ObraCreate, ObraUpdate]):
    """Serviço para gerenciar obras."""

    def __init__(self, db: Session):
        super().__init__(Obra, db)

    def create(self, data: ObraCreate) -> Obra:
        """
        Cria uma nova obra.
        CORREÇÕES:
        - Verifica duplicidade de código
        - Valida formato do código
        - Verifica responsável
        """
        if data.responsavel_id:
            responsavel = self.db.query(Usuario).filter(Usuario.id == data.responsavel_id).first()
            if not responsavel:
                raise NotFoundError(f"Usuário responsável com ID {data.responsavel_id} não encontrado.")

        # Valida código
        if not data.codigo or not data.codigo.strip():
            raise ValidationError("Código da obra é obrigatório.")
        
        # Verifica duplicidade
        existente = self.db.query(Obra).filter(Obra.codigo == data.codigo).first()
        if existente:
            raise DuplicateError(f"Obra com código '{data.codigo}' já existe.")

        return super().create(data)

    def update(self, id: int, data: ObraUpdate) -> Obra:
        """
        Atualiza uma obra.
        CORREÇÃO: Verifica duplicidade de código se estiver sendo alterado.
        """
        obj = self.get(id)
        update_data = data.model_dump(exclude_unset=True)

        if data.responsavel_id is not None:
            responsavel = self.db.query(Usuario).filter(Usuario.id == data.responsavel_id).first()
            if not responsavel:
                raise NotFoundError(f"Usuário responsável com ID {data.responsavel_id} não encontrado.")

        if "codigo" in update_data and update_data["codigo"]:
            existente = (
                self.db.query(Obra)
                .filter(Obra.codigo == update_data["codigo"], Obra.id != id)
                .first()
            )
            if existente:
                raise DuplicateError(f"Obra com código '{update_data['codigo']}' já existe.")

        return super().update(id, data)

    def get_by_codigo(self, codigo: str) -> Obra:
        """Busca obra por código único."""
        obj = self.db.query(self.model).filter(self.model.codigo == codigo).first()
        if not obj:
            raise NotFoundError(f"Obra com código {codigo} não encontrada.")
        return obj

    def list_by_status(self, status: str, skip: int = 0, limit: int = 100):
        """
        Lista obras por status.
        CORREÇÃO: Valida status e ordena resultados.
        """
        status_validos = {"rascunho", "ativo", "pausado", "concluido", "cancelado"}
        if status.lower() not in status_validos:
            raise ValidationError(f"Status inválido: {status}. Valores permitidos: {status_validos}")
        
        return (
            self.db.query(self.model)
            .filter(self.model.status == status)
            .order_by(self.model.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
