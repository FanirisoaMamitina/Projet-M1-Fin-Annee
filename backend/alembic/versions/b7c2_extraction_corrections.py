"""add extraction correction history

Revision ID: b7c2_extraction_corrections
Revises: a3d5782cd1fe
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c2_extraction_corrections"
down_revision = "a3d5782cd1fe"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "extraction_corrections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cv_id", sa.Integer(), sa.ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field", sa.String(length=20), nullable=False),
        sa.Column("action", sa.String(length=10), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extraction_corrections_cv_id", "extraction_corrections", ["cv_id"])

def downgrade():
    op.drop_index("ix_extraction_corrections_cv_id", table_name="extraction_corrections")
    op.drop_table("extraction_corrections")
