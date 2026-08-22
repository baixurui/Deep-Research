from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_citation_traces"
down_revision = "0004_report_drafts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    citation_support_status = postgresql.ENUM(
        "direct_support",
        "weak_support",
        "missing_evidence",
        "source_unavailable",
        name="citation_support_status",
        create_type=False,
    )
    citation_support_status.create(bind, checkfirst=True)

    op.create_table(
        "citation_traces",
        sa.Column("citation_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("draft_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evidence.evidence_id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sources.source_id", ondelete="SET NULL"), nullable=True),
        sa.Column("citation_key", sa.String(length=512), nullable=False),
        sa.Column("citation_label", sa.String(length=64), nullable=False),
        sa.Column("section_id", sa.String(length=255), nullable=False),
        sa.Column("section_title", sa.String(length=255), nullable=False),
        sa.Column("claim_id", sa.String(length=255), nullable=False),
        sa.Column("claim_type", sa.String(length=64), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("claim_status", sa.String(length=64), nullable=False),
        sa.Column("support_status", citation_support_status, nullable=False),
        sa.Column("support_score", sa.Integer(), nullable=False),
        sa.Column("support_reason", sa.Text(), nullable=False),
        sa.Column("quote_excerpt", sa.Text(), nullable=True),
        sa.Column("source_location", sa.String(length=255), nullable=True),
        sa.Column("source_name", sa.String(length=255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evidence_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("draft_id", "citation_key", name="uq_citation_traces_draft_key"),
    )
    op.create_index("ix_citation_traces_task_id", "citation_traces", ["task_id"])
    op.create_index("ix_citation_traces_draft_id", "citation_traces", ["draft_id"])
    op.create_index("ix_citation_traces_evidence_id", "citation_traces", ["evidence_id"])
    op.create_index("ix_citation_traces_source_id", "citation_traces", ["source_id"])
    op.create_index("ix_citation_traces_support_status", "citation_traces", ["support_status"])


def downgrade() -> None:
    op.drop_index("ix_citation_traces_support_status", table_name="citation_traces")
    op.drop_index("ix_citation_traces_source_id", table_name="citation_traces")
    op.drop_index("ix_citation_traces_evidence_id", table_name="citation_traces")
    op.drop_index("ix_citation_traces_draft_id", table_name="citation_traces")
    op.drop_index("ix_citation_traces_task_id", table_name="citation_traces")
    op.drop_table("citation_traces")

    bind = op.get_bind()
    postgresql.ENUM(name="citation_support_status").drop(bind, checkfirst=True)
