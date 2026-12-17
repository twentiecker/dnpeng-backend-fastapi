"""Add the queue for deleting project files after commit."""

from alembic import op
import sqlalchemy as sa

revision = "1b2fde0d73c1"
down_revision = "4cd9ae234d5b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "project_file_deletions",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("file_path", sa.String(), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_project_file_deletions_next_attempt_at"),
        "project_file_deletions",
        ["next_attempt_at"],
    )


def downgrade():
    op.drop_table("project_file_deletions")
