"""Store complete uploader emails in Monitoring."""

from alembic import op
import sqlalchemy as sa


revision = "f49fe558af8e"
down_revision = "a372b6923a47"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "monitoring", "uploaded_by", existing_type=sa.String(100), type_=sa.Text()
    )


def downgrade():
    op.alter_column(
        "monitoring", "uploaded_by", existing_type=sa.Text(), type_=sa.String(100)
    )
