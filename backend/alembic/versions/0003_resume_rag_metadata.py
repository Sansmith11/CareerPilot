"""Add resume RAG ingestion metadata.

Revision ID: 0003_resume_rag_metadata
Revises: 0002_jobs_and_matches
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_resume_rag_metadata"
down_revision: Union[str, None] = "0002_jobs_and_matches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("resumes", sa.Column("rag_chunk_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("resumes", sa.Column("rag_ingested_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("resumes", "rag_ingested_at")
    op.drop_column("resumes", "rag_chunk_count")
