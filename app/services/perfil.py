# app/services/perfil.py
from typing import List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Perfil
from app.schemas import PerfilCreate, PerfilUpdate
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError


class PerfilService(BaseService[Perfil, PerfilCreate, PerfilUpdate]):
    """
    Serviço para gerenciar perfis de usuário.
    CORREÇÕES:
    - Verifica duplicidade de nome
    - Protege perfil admin contra deleção
    - Verifica usuários associados antes de deletar
    """

    def __init__(self, db: Session):
        super().__init__(Perfil, db)

    def get_by_nome(self, nome: str) -> Perfil:
        """Busca um perfil pelo nome (único)."""
        obj = self.db.query(self.model).filter(self.model.nome == nome).first()
        if not obj:
            raise NotFoundError(f"Perfil com nome '{nome}' não encontrado.")
        return obj

    def create(self, data: PerfilCreate) -> Perfil:
        existente = (
            self.db.query(Perfil)
            .filter(func.lower(Perfil.nome) == data.nome.strip().lower())
            .first()
        )
        if existente:
            raise DuplicateError(f"Perfil '{data.nome}' já existe.")
        return super().create(data)

    def update(self, id: int, data: PerfilUpdate) -> Perfil:
        """CORREÇÃO: Verifica duplicidade se nome estiver sendo alterado."""
        update_data = data.model_dump(exclude_unset=True)
        if "nome" in update_data:
            atual = self.get(id)
            # Renaming the admin profile away would lock every admin out.
            if atual.nome.strip().lower() in ("admin", "administrador") and \
                    update_data["nome"].strip().lower() not in ("admin", "administrador"):
                raise ValidationError(
                    "Não é permitido renomear o perfil de administrador."
                )
            existente = (
                self.db.query(Perfil)
                .filter(func.lower(Perfil.nome) == update_data["nome"].strip().lower(), Perfil.id != id)
                .first()
            )
            if existente:
                raise DuplicateError(f"Perfil '{update_data['nome']}' já existe.")
        return super().update(id, data)

    def delete(self, id: int) -> None:
        """
        Remove um perfil.
        CORREÇÕES:
        - Protege perfil admin
        - Verifica usuários associados
        """
        perfil = self.get(id)
        
        # Proteção contra deleção do perfil admin
        if perfil.nome.lower() in ("admin", "administrador"):
            raise ValidationError("Não é permitido excluir o perfil de administrador.")
        
        # Verifica se há usuários usando este perfil
        if hasattr(perfil, 'usuarios') and perfil.usuarios:
            raise ValidationError(
                f"Não é possível excluir o perfil. "
                f"Existem {len(perfil.usuarios)} usuário(s) associado(s)."
            )
        
        # Perfil has no `ativo`: with no users attached the row is
        # removed for real (FK RESTRICT is the backstop).
        self.hard_delete(id)

    def list_all(self) -> List[Perfil]:
        """
        CORREÇÃO: Método renomeado de list_ativos para list_all.
        Retorna todos os perfis.
        """
        return self.db.query(self.model).order_by(self.model.id).all()

