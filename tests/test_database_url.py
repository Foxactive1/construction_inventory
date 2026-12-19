from sqlalchemy.engine.url import make_url

from app.core.config import normalize_database_url

NEON = "postgresql://user:pass@ep-x-pooler.sa-east-1.aws.neon.tech/db?sslmode=require"


def test_plain_url_unchanged():
    assert normalize_database_url(NEON) == NEON
    assert make_url(normalize_database_url(NEON)).host.endswith("neon.tech")


def test_psql_command_and_quotes_are_stripped():
    assert normalize_database_url(f"psql '{NEON}'") == NEON
    assert normalize_database_url(f'"{NEON}"') == NEON


def test_env_prefix_and_legacy_scheme():
    assert normalize_database_url(f"DATABASE_URL={NEON}") == NEON
    legacy = NEON.replace("postgresql://", "postgres://")
    assert normalize_database_url(legacy) == NEON


def test_sqlite_unchanged():
    assert normalize_database_url("sqlite:///./x.db") == "sqlite:///./x.db"
