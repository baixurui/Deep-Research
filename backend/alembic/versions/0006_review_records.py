from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_review_records"
down_revision = "0005_citation_traces"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    quality_review_status = postgresql.ENUM(
        "passed",
        "needs_revision",
        "blocked",
        name="quality_review_status",
        create_type=False,
    )
    quality_review_status.create(bind, checkfirst=True)

    op.create_table(
        "review_records",
        sa.Column("review_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("draft_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", quality_review_status, nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=False),
        sa.Column("citation_coverage_percent", sa.Integer(), nullable=False),
        sa.Column("direct_support_percent", sa.Integer(), nullable=False),
        sa.Column("weak_support_percent", sa.Integer(), nullable=False),
        sa.Column("claim_count", sa.Integer(), nullable=False),
        sa.Column("citation_count", sa.Integer(), nullable=False),
        sa.Column("blocker_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("thresholds", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("findings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("section_reviews", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("required_actions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_review_records_task_id", "review_records", ["task_id"])
    op.create_index("ix_review_records_draft_id", "review_records", ["draft_id"])
    op.create_index("ix_review_records_status", "review_records", ["status"])
    op.create_index("ix_review_records_input_fingerprint", "review_records", ["input_fingerprint"])


def downgrade() -> None:
    op.drop_index("ix_review_records_input_fingerprint", table_name="review_records")
    op.drop_index("ix_review_records_status", table_name="review_records")
    op.drop_index("ix_review_records_draft_id", table_name="review_records")
    op.drop_index("ix_review_records_task_id", table_name="review_records")
    op.drop_table("review_records")

    bind = op.get_bind()
    postgresql.ENUM(name="quality_review_status").drop(bind, checkfirst=True)
