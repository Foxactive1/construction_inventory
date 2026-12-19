# app/services/usuario.py
import re

from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.roles import ADMIN_LEVEL, role_level
from app.models import Perfil, Usuario
from app.schemas import UsuarioCreate, UsuarioUpdate
from app.services.auditoria import registrar_auditoria, snapshot
from app.services.base import BaseService
from app.services.exceptions import (
    DuplicateError,
    InvalidEmailError,
    NotFoundError,
    ValidationError,
    WeakPasswordError,
)

# OWASP Password Storage Cheat Sheet: PBKDF2-HMAC-SHA256 >= 600_000
# iterations. Existing hashes keep verifying (rounds are encoded in
# the hash string); only new hashes use the stronger cost.
PBKDF2_ROUNDS = 600_000
pwd_context = CryptContext(
    schemes=["pbkdf2_sha256"],
    deprecated="auto",
    pbkdf2_sha256__default_rounds=PBKDF2_ROUNDS,
)

# Hash of a throwaway value at the current cost, verified when the
# email does not exist so unknown-email and wrong-password logins pay
# the same hashing time (no blocking sleep, no timing oracle).
_DUMMY_HASH = (
    "$pbkdf2-sha256$600000$gvBey7m3lnIuRWgNIQSgNA$"
    "wDzxLKimJVnU.C10fwgh3Rl35E2bMlksAohHZadRzlc"
)

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

SENHA_MINIMA = 12
SENHA_MAXIMA = 128


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


class UsuarioService(BaseService[Usuario, UsuarioCreate, UsuarioUpdate]):
    """Serviço para gerenciar usuários."""

    def __init__(self, db: Session):
        super().__init__(Usuario, db)

    def _validar_email(self, email: str) -> None:
        if not email or not EMAIL_REGEX.match(email):
            raise InvalidEmailError("Email inválido.")

    def _validar_senha(self, senha: str) -> None:
        if len(senha) < SENHA_MINIMA:
            raise WeakPasswordError(f"Senha deve ter no mínimo {SENHA_MINIMA} caracteres.")
        if len(senha) > SENHA_MAXIMA:
            raise WeakPasswordError(f"Senha deve ter no máximo {SENHA_MAXIMA} caracteres.")
        if not re.search(r"[A-Z]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 letra maiúscula.")
        if not re.search(r"[a-z]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 letra minúscula.")
        if not re.search(r"[0-9]", senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 número.")
        if not re.search(r'[!@#$%^&*(),.?\\":{}|<>]', senha):
            raise WeakPasswordError("Senha deve conter pelo menos 1 caractere especial.")

    def _email_existe(self, email: str, excluir_id: int = None) -> bool:
        query = self.db.query(Usuario).filter(func.lower(Usuario.email) == normalize_email(email))
        if excluir_id:
            query = query.filter(Usuario.id != excluir_id)
        return query.first() is not None

    # --- anti-lockout guards (pacote 3, item 6) -------------------------
    def _outros_admins_ativos(self, excluir_id: int) -> int:
        return (
            self.db.query(Usuario)
            .join(Perfil, Perfil.id == Usuario.perfil_id)
            .filter(
                Usuario.id != excluir_id,
                Usuario.ativo.is_(True),
                func.lower(Perfil.nome).in_(("admin", "administrador")),
            )
            .count()
        )

    def _guard_lockout(self, alvo: Usuario, *, ator, novo_ativo, novo_perfil) -> None:
        """Block self-inactivation/demotion and losing the last admin."""
        if ator is not None and ator.id == alvo.id:
            if novo_ativo is False:
                raise ValidationError("Você não pode inativar a própria conta.")
            if novo_perfil is not None and role_level(alvo) >= ADMIN_LEVEL:
                destino = _PerfilHolder(novo_perfil)
                if role_level(destino) < ADMIN_LEVEL:
                    raise ValidationError("Você não pode rebaixar o próprio perfil de administrador.")
        perde_admin = role_level(alvo) >= ADMIN_LEVEL and alvo.ativo and (
            novo_ativo is False
            or (novo_perfil is not None and role_level(_PerfilHolder(novo_perfil)) < ADMIN_LEVEL)
        )
        if perde_admin and self._outros_admins_ativos(alvo.id) == 0:
            raise ValidationError(
                "Operação bloqueada: este é o último administrador ativo do sistema."
            )

    def create(self, data: UsuarioCreate) -> Usuario:
        email = normalize_email(str(data.email))
        self._validar_email(email)
        self._validar_senha(data.senha)
        if self._email_existe(email):
            raise DuplicateError("Email já está em uso.")
        perfil = self.db.query(Perfil).filter(Perfil.id == data.perfil_id).first()
        if not perfil:
            raise NotFoundError(f"Perfil com ID {data.perfil_id} não encontrado.")
        obj_data = data.model_dump(exclude={"senha"})
        obj_data["email"] = email
        obj_data["senha_hash"] = pwd_context.hash(data.senha)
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
            raise DuplicateError("Email já está em uso.") from None

    def update(self, id: int, data: UsuarioUpdate, ator: Usuario = None) -> Usuario:
        obj = (
            self.db.query(Usuario)
            .options(selectinload(Usuario.perfil))
            .filter(Usuario.id == id)
            .first()
        )
        if not obj:
            raise NotFoundError(f"Usuario com ID {id} não encontrado.")
        dados_antes = snapshot(obj)
        update_data = data.model_dump(exclude_unset=True)

        novo_perfil = None
        if "perfil_id" in update_data:
            novo_perfil = self.db.query(Perfil).filter(Perfil.id == update_data["perfil_id"]).first()
            if not novo_perfil:
                raise NotFoundError(f"Perfil com ID {update_data['perfil_id']} não encontrado.")
        self._guard_lockout(
            obj, ator=ator, novo_ativo=update_data.get("ativo"), novo_perfil=novo_perfil
        )

        if "email" in update_data:
            update_data["email"] = normalize_email(str(update_data["email"]))
            self._validar_email(update_data["email"])
            if self._email_existe(update_data["email"], excluir_id=id):
                raise DuplicateError("Email já está em uso.")
        if "senha" in update_data:
            self._validar_senha(update_data["senha"])
            update_data["senha_hash"] = pwd_context.hash(update_data.pop("senha"))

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
            raise DuplicateError("Email já está em uso.") from None

    def delete(self, id: int, ator: Usuario = None) -> None:
        """Soft delete (inativação) com as mesmas guardas anti-lockout."""
        obj = (
            self.db.query(Usuario)
            .options(selectinload(Usuario.perfil))
            .filter(Usuario.id == id)
            .first()
        )
        if not obj:
            raise NotFoundError(f"Usuario com ID {id} não encontrado.")
        self._guard_lockout(obj, ator=ator, novo_ativo=False, novo_perfil=None)
        super().delete(id)

    def get_by_email(self, email: str) -> Usuario:
        obj = (
            self.db.query(self.model)
            .options(selectinload(Usuario.perfil))
            .filter(func.lower(self.model.email) == normalize_email(email))
            .first()
        )
        if not obj:
            raise NotFoundError("Usuário não encontrado.")
        return obj

    def authenticate(self, email: str, senha: str) -> Usuario:
        try:
            usuario = self.get_by_email(email)
        except NotFoundError:
            # Same hashing cost as a real verify; result discarded.
            pwd_context.verify(senha, _DUMMY_HASH)
            raise ValidationError("Credenciais inválidas.") from None
        if not pwd_context.verify(senha, usuario.senha_hash):
            raise ValidationError("Credenciais inválidas.")
        if not usuario.ativo:
            raise ValidationError("Usuário inativo.")
        return usuario


class _PerfilHolder:
    """Adapter so role_level() can score a bare Perfil row."""

    def __init__(self, perfil):
        self.perfil = perfil
