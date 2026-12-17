"""Track user session versions to revoke tokens after password changes."""

from alembic import op
import sqlalchemy as sa


revision = "a372b6923a47"
down_revision = "1b2fde0d73c1"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )


def downgrade():
    op.drop_column("users", "session_version")
