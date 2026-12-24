"""Cache public skill counts and activity alongside each tracker user."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "020_profile_stats"
down_revision = "470babbc21a0"


def upgrade():
    op.add_column("users", sa.Column("stats", JSONB(), nullable=True))


def downgrade():
    op.drop_column("users", "stats")
