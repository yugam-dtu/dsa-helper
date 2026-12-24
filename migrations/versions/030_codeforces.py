"""Optional Codeforces connection and a bounded public activity snapshot."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "030_codeforces"
down_revision = "020_profile_stats"


def upgrade():
    op.add_column("users", sa.Column("codeforces", sa.String(), nullable=True))
    op.add_column("users", sa.Column("cf_snapshot", JSONB(), nullable=True))
    op.add_column("users", sa.Column("cf_error", sa.String(), nullable=True))


def downgrade():
    op.drop_column("users", "cf_error")
    op.drop_column("users", "cf_snapshot")
    op.drop_column("users", "codeforces")
