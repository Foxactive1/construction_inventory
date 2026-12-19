from sqlalchemy.engine.url import make_url

from app.core.config import normalize_database_url

NEON = "postgresql+psycopg2://user:pass@ep-x-pooler.sa-east-1.aws.neon.tech/db?sslmode=require"


def test_plain_url_unchanged():
    assert normalize_database_url(NEON) == NEON
    # Bare postgresql:// must gain the psycopg2 driver (SQLAlchemy 2.1
    # would otherwise look for psycopg v3, which is not installed).
    bare = NEON.replace("postgresql+psycopg2://", "postgresql://")
    assert normalize_database_url(bare) == NEON
    assert make_url(normalize_database_url(bare)).drivername == "postgresql+psycopg2"
    assert make_url(normalize_database_url(NEON)).host.endswith("neon.tech")


def test_psql_command_and_quotes_are_stripped():
    bare = NEON.replace("postgresql+psycopg2://", "postgresql://")
    assert normalize_database_url(f"psql '{bare}'") == NEON
    assert normalize_database_url(f'"{bare}"') == NEON


def test_env_prefix_and_legacy_scheme():
    bare = NEON.replace("postgresql+psycopg2://", "postgresql://")
    assert normalize_database_url(f"DATABASE_URL={bare}") == NEON
    legacy = NEON.replace("postgresql+psycopg2://", "postgres://")
    assert normalize_database_url(legacy) == NEON


def test_sqlite_unchanged():
    assert normalize_database_url("sqlite:///./x.db") == "sqlite:///./x.db"
