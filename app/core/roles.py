"""Central role levels (RBAC) shared by deps, endpoints and services.

Single source of truth so ``administrador`` is treated exactly like
``admin`` everywhere (audit pacote 3, item 4). Unknown/missing profiles
are denied by default (level -1, least privilege).
"""
from __future__ import annotations

ROLE_LEVELS = {
    "visitante": 0,
    "usuario": 1,
    "operador": 2,
    "almoxarife": 2,
    "gerente": 3,
    "gestor": 3,
    "admin": 4,
    "administrador": 4,
}

ADMIN_LEVEL = 4
GERENTE_LEVEL = 3
OPERADOR_LEVEL = 2
USUARIO_LEVEL = 1
VISITANTE_LEVEL = 0

# Per-obra papel (ObraUsuario.papel) levels. A known papel caps the
# effective level inside that obra (e.g. an almoxarife invited as
# "visitante" only observes); unknown/free-text papeis do not cap.
PAPEL_LEVELS = {
    "visitante": 0,
    "observador": 0,
    "colaborador": 1,
    "usuario": 1,
    "solicitante": 1,
    "operador": 2,
    "almoxarife": 2,
    "gerente": 3,
    "gestor": 3,
    "responsavel": 3,
    "responsável": 3,
}


def role_name(user) -> str:
    profile = getattr(user, "perfil", None)
    name = getattr(profile, "nome", "") if profile else ""
    return str(name or "").strip().lower()


def role_level(user) -> int:
    return ROLE_LEVELS.get(role_name(user), -1)


def is_admin_user(user) -> bool:
    return role_level(user) >= ADMIN_LEVEL


def has_min_level(user, minimum: int) -> bool:
    return role_level(user) >= minimum


def papel_level(papel) -> int | None:
    """Level for a per-obra papel, or None when unknown/free-text."""
    if not papel:
        return None
    return PAPEL_LEVELS.get(str(papel).strip().lower())
