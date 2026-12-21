"""cv_name_status : statut de fiabilité du nom du propriétaire d'un CV"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c5e8a1b7d390"
down_revision: Union[str, None] = "a3d5782cd1fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # Les CV déjà présents gardent le statut « extracted » (leur nom a déjà été renseigné).
    with op.batch_alter_table("cvs") as batch:
        batch.add_column(sa.Column("name_status", sa.String(length=24), nullable=False, server_default="extracted"))

def downgrade() -> None:
    with op.batch_alter_table("cvs") as batch:
        batch.drop_column("name_status")
