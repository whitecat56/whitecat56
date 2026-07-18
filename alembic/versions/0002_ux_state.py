"""Add UX activity and richer favorite metadata.

Revision ID: 0002_ux_state
Revises: 0001_initial
Create Date: 2026-07-18
"""

import sqlalchemy as sa

from alembic import op

revision = "0002_ux_state"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.add_column(
        "search_history",
        sa.Column("results_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("favorites", sa.Column("duration_seconds", sa.Integer(), nullable=True))
    op.add_column(
        "favorites", sa.Column("source", sa.String(80), nullable=False, server_default="unknown")
    )
    op.add_column("favorites", sa.Column("download_url", sa.Text(), nullable=True))
    op.add_column("favorites", sa.Column("year", sa.Integer(), nullable=True))
    op.add_column("favorites", sa.Column("genre", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("favorites", "genre")
    op.drop_column("favorites", "year")
    op.drop_column("favorites", "download_url")
    op.drop_column("favorites", "source")
    op.drop_column("favorites", "duration_seconds")
    op.drop_column("search_history", "results_count")
    op.drop_column("users", "last_seen_at")
