"""Store target titles and open-vocabulary skill review states.

Revision ID: f4c20e118a91
Revises: e27ac4d916b2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f4c20e118a91"
down_revision: Union[str, Sequence[str], None] = "e27ac4d916b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cvs", sa.Column("target_title", sa.String(length=200), nullable=True))
    op.add_column("cv_skills", sa.Column("status", sa.String(length=20), server_default="confirmed", nullable=False))
    op.add_column("cv_skills_auto", sa.Column("status", sa.String(length=20), server_default="confirmed", nullable=False))


def downgrade() -> None:
    op.drop_column("cv_skills_auto", "status")
    op.drop_column("cv_skills", "status")
    op.drop_column("cvs", "target_title")
