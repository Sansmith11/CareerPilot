"""Create generated document and interview preparation tables.

Revision ID: 0005_ai_generations
Revises: 0004_applications
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_ai_generations"
down_revision: Union[str, None] = "0004_applications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generated_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("storage_path", sa.String(length=1000), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_generated_documents_resume_id", "generated_documents", ["resume_id"])
    op.create_index("ix_generated_documents_job_id", "generated_documents", ["job_id"])
    op.create_index("ix_generated_documents_resume_job", "generated_documents", ["resume_id", "job_id"])
    op.create_table(
        "interview_preparations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_interview_preparations_resume_id", "interview_preparations", ["resume_id"])
    op.create_index("ix_interview_preparations_job_id", "interview_preparations", ["job_id"])
    op.create_index("ix_interview_preparations_resume_job", "interview_preparations", ["resume_id", "job_id"])


def downgrade() -> None:
    op.drop_index("ix_interview_preparations_resume_job", table_name="interview_preparations")
    op.drop_index("ix_interview_preparations_job_id", table_name="interview_preparations")
    op.drop_index("ix_interview_preparations_resume_id", table_name="interview_preparations")
    op.drop_table("interview_preparations")
    op.drop_index("ix_generated_documents_resume_job", table_name="generated_documents")
    op.drop_index("ix_generated_documents_job_id", table_name="generated_documents")
    op.drop_index("ix_generated_documents_resume_id", table_name="generated_documents")
    op.drop_table("generated_documents")
