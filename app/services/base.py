# app/services/base.py
from typing import Generic, TypeVar, Type, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import logging

from app.models.base import Base
from app.services.exceptions import NotFoundError, DuplicateError, TransactionError, ValidationError

logger = logging.getLogger(__name__)

ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType")
UpdateSchemaType = TypeVar("UpdateSchemaType")


class BaseService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    def __init__(self, model: Type[ModelType], db: Session):
        self.model = model
        self.db = db

    def get(self, id: int) -> ModelType:
        if id <= 0:
            raise ValidationError(f"ID deve ser maior que zero. Recebido: {id}")
        obj = self.db.query(self.model).filter(self.model.id == id).first()
        if not obj:
            raise NotFoundError(f"{self.model.__name__} com ID {id} não encontrado.")
        return obj

    def get_for_update(self, id: int) -> ModelType:
        """Load a row for a status transition, locking it first.

        ``with_for_update`` takes the row lock on PostgreSQL (SQLite
        serializes writes at database level) and ``populate_existing``
        refreshes an instance already present in the identity map, so the
        status check that follows never runs on a stale copy loaded
        earlier in the request (e.g. by an access check).
        """
        if id <= 0:
            raise ValidationError(f"ID deve ser maior que zero. Recebido: {id}")
        obj = (
            self.db.query(self.model)
            .filter(self.model.id == id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if not obj:
            raise NotFoundError(f"{self.model.__name__} com ID {id} não encontrado.")
        return obj

    def get_all(self, skip: int = 0, limit: int = 100) -> List[ModelType]:
        if skip < 0:
            skip = 0
        if limit < 1:
            limit = 1
        if limit > 1000:
            limit = 1000
        return (
            self.db.query(self.model)
            .order_by(self.model.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def create(self, data: CreateSchemaType) -> ModelType:
        obj = self.model(**data.model_dump())
        self.db.add(obj)
        try:
            self.db.commit()
            self.db.refresh(obj)
            logger.info(f"{self.model.__name__} criado: ID={obj.id}")
            return obj
        except IntegrityError as e:
            self.db.rollback()
            logger.warning(f"IntegrityError ao criar {self.model.__name__}: {e}")
            raise DuplicateError("Registro duplicado ou violação de integridade.")
        except SQLAlchemyError as e:
            self.db.rollback()
            logger.error(f"Erro SQL ao criar {self.model.__name__}: {e}")
            raise TransactionError("Erro ao salvar no banco de dados.")

    def update(self, id: int, data: UpdateSchemaType) -> ModelType:
        obj = self.get(id)
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(obj, key, value)
        try:
            self.db.commit()
            self.db.refresh(obj)
            logger.info(f"{self.model.__name__} atualizado: ID={id}")
            return obj
        except IntegrityError as e:
            self.db.rollback()
            logger.warning(f"IntegrityError ao atualizar {self.model.__name__} {id}: {e}")
            raise DuplicateError("Registro duplicado ou violação de integridade.")
        except SQLAlchemyError as e:
            self.db.rollback()
            logger.error(f"Erro SQL ao atualizar {self.model.__name__} {id}: {e}")
            raise TransactionError("Erro ao atualizar no banco de dados.")

    def delete(self, id: int) -> None:
        obj = self.get(id)
        if hasattr(obj, 'ativo'):
            obj.ativo = False
            try:
                self.db.commit()
                logger.info(f"{self.model.__name__} {id} desativado (soft delete)")
            except SQLAlchemyError as e:
                self.db.rollback()
                logger.error(f"Erro ao desativar {self.model.__name__} {id}: {e}")
                raise TransactionError("Erro ao remover registro.")
        else:
            logger.error(
                f"Tentativa de delete em {self.model.__name__} sem campo 'ativo'."
            )
            raise TransactionError(
                f"Não é possível remover {self.model.__name__}: soft delete não implementado."
            )

    def hard_delete(self, id: int) -> None:
        obj = self.get(id)
        self.db.delete(obj)
        try:
            self.db.commit()
            logger.warning(f"{self.model.__name__} {id} REMOVIDO FISICAMENTE (hard delete)")
        except SQLAlchemyError as e:
            self.db.rollback()
            logger.error(f"Erro ao remover {self.model.__name__} {id}: {e}")
            raise TransactionError("Erro ao remover registro permanentemente.")