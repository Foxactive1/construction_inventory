from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.deps import _require_level, _role_level, ROLE_LEVELS
from app.core.config import Settings


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("visitante", 0),
        ("usuario", 1),
        ("operador", 2),
        ("almoxarife", 2),
        ("gestor", 3),
        ("gerente", 3),
        ("admin", 4),
        ("administrador", 4),
        ("perfil-desconhecido", -1),
        ("", -1),
    ],
)
def test_role_level_is_explicit_and_least_privilege(role, expected):
    user = SimpleNamespace(perfil=SimpleNamespace(nome=role))
    assert _role_level(user) == expected


def test_missing_profile_is_denied_by_default():
    assert _role_level(SimpleNamespace(perfil=None)) == -1


def test_user_below_required_level_gets_403():
    user = SimpleNamespace(perfil=SimpleNamespace(nome="usuario"))
    with pytest.raises(HTTPException) as exc:
        _require_level(user, 2, "forbidden")
    assert exc.value.status_code == 403


def test_user_at_required_level_is_allowed():
    user = SimpleNamespace(perfil=SimpleNamespace(nome="almoxarife"))
    assert _require_level(user, 2, "forbidden") is user


def test_production_requires_strong_secret_and_explicit_origins(monkeypatch):
    config = Settings()
    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(config, "SECRET_KEY", "short")
    monkeypatch.setattr(config, "CORS_ORIGINS", [])
    with pytest.raises(RuntimeError):
        config.validate()


def test_development_does_not_require_production_secrets(monkeypatch):
    config = Settings()
    monkeypatch.setattr(config, "ENVIRONMENT", "development")
    monkeypatch.setattr(config, "SECRET_KEY", "")
    config.validate()
