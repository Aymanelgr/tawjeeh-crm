"""add centralized application settings

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "application_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_name", sa.String(length=160), nullable=False),
        sa.Column("default_language", sa.String(length=10), nullable=False),
        sa.Column("currency_code", sa.String(length=10), nullable=False),
        sa.Column("timezone", sa.String(length=80), nullable=False),
        sa.Column("consent_text_en", sa.Text(), nullable=False),
        sa.Column("consent_text_fr", sa.Text(), nullable=False),
        sa.Column("scoring_config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("application_settings")
