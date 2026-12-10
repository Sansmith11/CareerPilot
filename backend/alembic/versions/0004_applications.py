"""Create application tracker table for MCP tools.

Revision ID: 0004_applications
Revises: 0003_resume_rag_metadata
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_applications"
down_revision: Union[str, None] = "0003_resume_rag_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="Saved", nullable=False),
        sa.Column("applied_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_applications_job_id", "applications", ["job_id"])
    op.create_index("ix_applications_job_status", "applications", ["job_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_applications_job_status", table_name="applications")
    op.drop_index("ix_applications_job_id", table_name="applications")
    op.drop_table("applications")
