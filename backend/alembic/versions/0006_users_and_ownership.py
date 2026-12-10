"""Add accounts and scope career records to their owners.

Revision ID: 0006_users_and_ownership
Revises: 0005_ai_generations
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_users_and_ownership"
down_revision: Union[str, None] = "0005_ai_generations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.add_column("resumes", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_resumes_owner_id_users", "resumes", "users", ["owner_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_resumes_owner_id", "resumes", ["owner_id"])
    op.add_column("jobs", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_jobs_owner_id_users", "jobs", "users", ["owner_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_jobs_owner_id", "jobs", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_jobs_owner_id", table_name="jobs")
    op.drop_constraint("fk_jobs_owner_id_users", "jobs", type_="foreignkey")
    op.drop_column("jobs", "owner_id")
    op.drop_index("ix_resumes_owner_id", table_name="resumes")
    op.drop_constraint("fk_resumes_owner_id_users", "resumes", type_="foreignkey")
    op.drop_column("resumes", "owner_id")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
