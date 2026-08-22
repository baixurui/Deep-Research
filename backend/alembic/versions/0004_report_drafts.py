from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_report_drafts"
down_revision = "0003_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    report_draft_status = postgresql.ENUM("draft", "ready", "needs_evidence", "failed", name="report_draft_status", create_type=False)
    report_draft_status.create(bind, checkfirst=True)

    op.create_table(
        "report_drafts",
        sa.Column("draft_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", report_draft_status, nullable=False),
        sa.Column("markdown", sa.Text(), nullable=False),
        sa.Column("sections", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evidence_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("chart_suggestions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("coverage", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("task_id", "version", name="uq_report_drafts_task_version"),
    )
    op.create_index("ix_report_drafts_task_id", "report_drafts", ["task_id"])
    op.create_index("ix_report_drafts_workspace_id", "report_drafts", ["workspace_id"])
    op.create_index("ix_report_drafts_status", "report_drafts", ["status"])
    op.create_index("ix_report_drafts_created_at", "report_drafts", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_report_drafts_created_at", table_name="report_drafts")
    op.drop_index("ix_report_drafts_status", table_name="report_drafts")
    op.drop_index("ix_report_drafts_workspace_id", table_name="report_drafts")
    op.drop_index("ix_report_drafts_task_id", table_name="report_drafts")
    op.drop_table("report_drafts")

    bind = op.get_bind()
    postgresql.ENUM(name="report_draft_status").drop(bind, checkfirst=True)
