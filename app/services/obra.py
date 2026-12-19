# app/services/obra.py
from sqlalchemy.orm import Session
from app.models import Obra, ObraUsuario, StatusObra, Usuario
from app.schemas import ObraCreate, ObraUpdate
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError


class ObraService(BaseService[Obra, ObraCreate, ObraUpdate]):
    """Serviço para gerenciar obras."""

    def __init__(self, db: Session):
        super().__init__(Obra, db)

    def _validate_responsavel(self, responsavel_id) -> None:
        if responsavel_id:
            responsavel = self.db.query(Usuario).filter(Usuario.id == responsavel_id).first()
            if not responsavel or not responsavel.ativo:
                raise NotFoundError(
                    f"Usuário responsável ativo com ID {responsavel_id} não encontrado."
                )

    def create(self, data: ObraCreate, criador_id: int = None) -> Obra:
        """
        Cria uma nova obra.
        CORREÇÕES:
        - Verifica duplicidade de código
        - Valida formato do código
        - Verifica responsável
        """
        self._validate_responsavel(data.responsavel_id)

        # Valida código
        if not data.codigo or not data.codigo.strip():
            raise ValidationError("Código da obra é obrigatório.")
        
        # Verifica duplicidade
        existente = self.db.query(Obra).filter(Obra.codigo == data.codigo).first()
        if existente:
            raise DuplicateError(f"Obra com código '{data.codigo}' já existe.")

        if criador_id is None:
            return super().create(data)
        # Atomic creation (item 7): obra + creator membership (gestor)
        # in a single transaction; a failure leaves no orphan obra.
        from app.services.exceptions import TransactionError
        from sqlalchemy.exc import IntegrityError

        obra = Obra(**data.model_dump())
        self.db.add(obra)
        try:
            self.db.flush()
            self.db.add(ObraUsuario(obra_id=obra.id, usuario_id=criador_id, papel="gestor"))
            self.db.flush()
            # Best-effort audit hook (never breaks the operation).
            self._auditar("CRIAR", obra)
            self.db.commit()
            self.db.refresh(obra)
            return obra
        except IntegrityError:
            self.db.rollback()
            raise DuplicateError(f"Obra com código '{data.codigo}' já existe.") from None
        except Exception:
            self.db.rollback()
            raise TransactionError("Erro ao criar a obra.") from None

    def update(self, id: int, data: ObraUpdate) -> Obra:
        """
        Atualiza uma obra.
        CORREÇÃO: Verifica duplicidade de código se estiver sendo alterado.
        """
        obj = self.get(id)
        update_data = data.model_dump(exclude_unset=True)

        if "responsavel_id" in update_data:
            self._validate_responsavel(update_data["responsavel_id"])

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
        try:
            status_enum = StatusObra(status.lower())
        except ValueError:
            raise ValidationError(
                f"Status inválido: {status}. Valores permitidos: "
                f"{sorted(s.value for s in StatusObra)}"
            ) from None
        return (
            self.db.query(self.model)
            .filter(self.model.status == status_enum)
            .order_by(self.model.id.desc())
            .offset(max(int(skip), 0))
            .limit(min(max(int(limit), 1), 1000))
            .all()
        )

    def delete(self, id: int) -> None:
        """Delete only an empty obra; otherwise 409 with the real reason
        (item 12: no misleading fixed conflict). History-bearing obras
        are closed via status=concluida instead."""
        obra = self.get(id)
        vinculos = {
            "estoques": len(obra.estoques),
            "solicitações": len(obra.solicitacoes),
            "pedidos": len(obra.pedidos),
            "contagens": len(obra.contagens),
        }
        ocupados = {nome: qtd for nome, qtd in vinculos.items() if qtd}
        if ocupados:
            detalhe = ", ".join(f"{qtd} {nome}" for nome, qtd in ocupados.items())
            raise ValidationError(
                f"Obra possui histórico ({detalhe}) e não pode ser excluída; "
                "encerre-a com status 'concluida'."
            )
        # Memberships are composition (CASCADE); remove the empty obra.
        self.hard_delete(id)
