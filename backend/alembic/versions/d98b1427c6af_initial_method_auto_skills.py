"""Track initial matching method and immutable automatic CV skills.

Revision ID: d98b1427c6af
Revises: b7c2_extraction_corrections, c5e8a1b7d390
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "d98b1427c6af"
down_revision: Union[str, Sequence[str], None] = ("b7c2_extraction_corrections", "c5e8a1b7d390")
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("match_results") as batch:
        batch.add_column(sa.Column("initial_method", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("reviewed_by_human", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE match_results SET initial_method = method WHERE initial_method IS NULL")
    with op.batch_alter_table("match_results") as batch:
        batch.alter_column("initial_method", existing_type=sa.String(length=20), nullable=False, server_default="keyword")

    op.create_table(
        "cv_skills_auto",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cv_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["cv_id"], ["cvs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cv_skills_auto_cv_id", "cv_skills_auto", ["cv_id"], unique=False)
    # Valeur de repli si le texte brut est absent : avant cette migration,
    # les compétences courantes étaient la seule source persistée.
    op.execute("INSERT INTO cv_skills_auto (cv_id, name, evidence) SELECT cv_id, name, evidence FROM cv_skills")
    context = op.get_context()
    if context.as_sql:
        return
    # Le texte extrait du document est conservé ; on peut reconstruire l’état
    # automatique d’origine sans recopier d’éventuelles corrections humaines.
    try:
        from app.services.documents import extract_structured
    except ImportError:
        return
    bind = op.get_bind()
    cvs = bind.execute(sa.text("SELECT id, extracted_text FROM cvs")).mappings().all()
    for cv in cvs:
        text = cv["extracted_text"] or ""
        if not text.strip():
            continue
        try:
            skills, _, _ = extract_structured(text)
        except Exception:
            continue
        bind.execute(sa.text("DELETE FROM cv_skills_auto WHERE cv_id = :cv_id"), {"cv_id": cv["id"]})
        if skills:
            bind.execute(
                sa.text("INSERT INTO cv_skills_auto (cv_id, name, evidence) VALUES (:cv_id, :name, :evidence)"),
                [{"cv_id": cv["id"], "name": name, "evidence": evidence} for name, evidence in skills],
            )


def downgrade() -> None:
    op.drop_index("ix_cv_skills_auto_cv_id", table_name="cv_skills_auto")
    op.drop_table("cv_skills_auto")
    with op.batch_alter_table("match_results") as batch:
        batch.drop_column("reviewed_by_human")
        batch.drop_column("initial_method")
