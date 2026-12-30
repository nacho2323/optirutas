"""Contador diario de la demo sin datos personales."""

import sqlalchemy as sa
from alembic import op

revision = "fca810de210a"
down_revision = "3f00b225523a"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "consumo_geoapify",
        sa.Column("dia", sa.Date(), primary_key=True),
        sa.Column("solicitudes", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("consumo_geoapify")
