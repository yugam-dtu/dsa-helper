"""Opt-in feedback and UTC day-seven return."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "040_pilot"
down_revision = "030_codeforces"


def upgrade():
    op.add_column("users", sa.Column("pilot", JSONB(), nullable=True))
    op.add_column(
        "users", sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("users", sa.Column("returned_day7", sa.Boolean(), nullable=True))


def downgrade():
    for field in ("returned_day7", "joined_at", "pilot"):
        op.drop_column("users", field)
