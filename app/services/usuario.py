# app/services/usuario.py
import re
import time
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models import Usuario, Perfil
from app.schemas import UsuarioCreate, UsuarioUpdate, UsuarioResponse
from app.services.auditoria import registrar_auditoria, snapshot
from app.services.base import BaseService
from app.services.exceptions import (
    ValidationError, NotFoundError, DuplicateError, WeakPasswordError, InvalidEmailError
)
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# Regex para validação de email - CORRIGIDO
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


class UsuarioService(BaseService[Usuario, UsuarioCreate, UsuarioUpdate]):
    """Serviço para gerenciar usuários."""

    def __init__(self, db: Session):
        super().__init__(Usuario, db)

    def _validar_email(self, email: str) -> None:
        if not email or not EMAIL_REGEX.match(email):
            raise InvalidEmailError(f"Email inválido: {email}")

    def _validar_senha(self, senha: str) -> None:
        if len(senha) < 8:
            raise WeakPasswordError("Senha deve ter no mínimo 8 caracteres.")
        if not re.search(r"[A-Z]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 letra maiúscula.")
        if not re.search(r"[a-z]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 letra minúscula.")
        if not re.search(r"[0-9]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 número.")
        # CORRIGIDO: aspas simples
        if not re.search(r'[!@#$%^&*(),.?\\":{}|<>]', senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 caractere especial.")

    def _email_existe(self, email: str, excluir_id: int = None) -> bool:
        query = self.db.query(Usuario).filter(Usuario.email == email)
        if excluir_id:
            query = query.filter(Usuario.id != excluir_id)
        return query.first() is not None

    def create(self, data: UsuarioCreate) -> Usuario:
        self._validar_email(data.email)
        self._validar_senha(data.senha)

        if self._email_existe(data.email):
            raise DuplicateError(f"Email {data.email} já está em uso.")

        perfil = self.db.query(Perfil).filter(Perfil.id == data.perfil_id).first()
        if not perfil:
            raise NotFoundError(f"Perfil com ID {data.perfil_id} não encontrado.")

        hashed = pwd_context.hash(data.senha)
        obj_data = data.model_dump(exclude={"senha"})
        obj_data["senha_hash"] = hashed
        obj = self.model(**obj_data)
        self.db.add(obj)
        try:
            self.db.flush()
            registrar_auditoria(
                self.db, entidade="Usuario", entidade_id=obj.id, acao="CRIAR",
                dados_depois=snapshot(obj),
            )
            self.db.commit()
            self.db.refresh(obj)
            return obj
        except IntegrityError:
            self.db.rollback()
            raise DuplicateError(f"Email {data.email} já está em uso.")

    def update(self, id: int, data: UsuarioUpdate) -> Usuario:
        obj = self.get(id)
        dados_antes = snapshot(obj)
        update_data = data.model_dump(exclude_unset=True)

        if "email" in update_data:
            self._validar_email(update_data["email"])
            if self._email_existe(update_data["email"], excluir_id=id):
                raise DuplicateError(f"Email {update_data['email']} já está em uso.")

        if "senha" in update_data:
            self._validar_senha(update_data["senha"])
            update_data["senha_hash"] = pwd_context.hash(update_data.pop("senha"))

        if "perfil_id" in update_data:
            perfil = self.db.query(Perfil).filter(Perfil.id == update_data["perfil_id"]).first()
            if not perfil:
                raise NotFoundError(f"Perfil com ID {update_data['perfil_id']} não encontrado.")

        for key, value in update_data.items():
            setattr(obj, key, value)

        try:
            self.db.flush()
            registrar_auditoria(
                self.db, entidade="Usuario", entidade_id=obj.id, acao="ATUALIZAR",
                dados_antes=dados_antes, dados_depois=snapshot(obj),
            )
            self.db.commit()
            self.db.refresh(obj)
            return obj
        except IntegrityError:
            self.db.rollback()
            raise DuplicateError(f"Email já está em uso.")

    def get_by_email(self, email: str) -> Usuario:
        obj = self.db.query(self.model).filter(self.model.email == email).first()
        if not obj:
            raise NotFoundError(f"Usuário com email {email} não encontrado.")
        return obj

    def authenticate(self, email: str, senha: str) -> Usuario:
        start_time = time.perf_counter()
        usuario = None
        senha_valida = False
        usuario_ativo = False

        try:
            usuario = self.get_by_email(email)
            senha_valida = pwd_context.verify(senha, usuario.senha_hash)
            usuario_ativo = usuario.ativo
        except NotFoundError:
            pass

        elapsed = (time.perf_counter() - start_time) * 1000
        if elapsed < 200:
            time.sleep((200 - elapsed) / 1000)

        if not usuario or not senha_valida:
            raise ValidationError("Credenciais inválidas.")
        if not usuario_ativo:
            raise ValidationError("Usuário inativo.")

        return usuario