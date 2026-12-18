"""Baseline schema creation without destructive changes.

Revision ID: 0001_baseline
Revises:
"""
from alembic import op
from app.models import Base
import app.models  # noqa: F401

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # create_all(checkfirst=True) creates only missing tables and preserves
    # all existing tables and rows. It intentionally does not alter columns.
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    # Baseline downgrade is intentionally a no-op to prevent accidental data loss.
    pass
