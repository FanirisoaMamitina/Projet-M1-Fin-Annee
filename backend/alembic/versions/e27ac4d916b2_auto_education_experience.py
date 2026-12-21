"""Add immutable automatic snapshots for education and experience.

Revision ID: e27ac4d916b2
Revises: d98b1427c6af
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e27ac4d916b2"
down_revision: Union[str, Sequence[str], None] = "d98b1427c6af"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cv_education_auto",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cv_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["cv_id"], ["cvs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cv_education_auto_cv_id", "cv_education_auto", ["cv_id"], unique=False)
    op.create_table(
        "cv_experience_auto",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cv_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["cv_id"], ["cvs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cv_experience_auto_cv_id", "cv_experience_auto", ["cv_id"], unique=False)

    context = op.get_context()
    if context.as_sql:
        return
    bind = op.get_bind()
    cvs = bind.execute(sa.text("SELECT id, extracted_text FROM cvs")).mappings().all()
    try:
        from app.services.documents import extract_structured
    except Exception:
        extract_structured = None

    for cv in cvs:
        education = experience = []
        if extract_structured and (cv["extracted_text"] or "").strip():
            try:
                _, education, experience = extract_structured(cv["extracted_text"] or "")
            except Exception:
                education = experience = []
        # Repli pour les bases anciennes sans texte exploitable ou sans parser importable.
        if not education:
            education = [row[0] for row in bind.execute(
                sa.text("SELECT text FROM cv_education WHERE cv_id = :cv_id"), {"cv_id": cv["id"]}
            ).all()]
        if not experience:
            experience = [row[0] for row in bind.execute(
                sa.text("SELECT text FROM cv_experience WHERE cv_id = :cv_id"), {"cv_id": cv["id"]}
            ).all()]
        if education:
            bind.execute(sa.text("INSERT INTO cv_education_auto (cv_id, text) VALUES (:cv_id, :text)"),
                         [{"cv_id": cv["id"], "text": text} for text in dict.fromkeys(education)])
        if experience:
            bind.execute(sa.text("INSERT INTO cv_experience_auto (cv_id, text) VALUES (:cv_id, :text)"),
                         [{"cv_id": cv["id"], "text": text} for text in dict.fromkeys(experience)])


def downgrade() -> None:
    op.drop_index("ix_cv_experience_auto_cv_id", table_name="cv_experience_auto")
    op.drop_table("cv_experience_auto")
    op.drop_index("ix_cv_education_auto_cv_id", table_name="cv_education_auto")
    op.drop_table("cv_education_auto")
