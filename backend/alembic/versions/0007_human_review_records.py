from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_human_review_records"
down_revision = "0006_review_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    human_review_status = postgresql.ENUM(
        "applied",
        "rejected",
        name="human_review_status",
        create_type=False,
    )
    human_review_revision_mode = postgresql.ENUM(
        "section_rerun",
        "manual_edit",
        "mixed",
        name="human_review_revision_mode",
        create_type=False,
    )
    human_review_status.create(bind, checkfirst=True)
    human_review_revision_mode.create(bind, checkfirst=True)

    op.create_table(
        "human_review_records",
        sa.Column("revision_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_draft_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False),
        sa.Column("result_draft_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("report_drafts.draft_id", ondelete="SET NULL")),
        sa.Column("quality_review_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("review_records.review_id", ondelete="SET NULL")),
        sa.Column("status", human_review_status, nullable=False),
        sa.Column("revision_mode", human_review_revision_mode, nullable=False),
        sa.Column("reviewer_id", sa.String(length=255), nullable=False),
        sa.Column("section_id", sa.String(length=255), nullable=False),
        sa.Column("instruction", sa.Text(), nullable=False),
        sa.Column("original_section_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("revised_section_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("required_actions_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("markdown_patch", sa.Text()),
        sa.Column("change_summary", sa.Text(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_human_review_records_task_id", "human_review_records", ["task_id"])
    op.create_index("ix_human_review_records_source_draft_id", "human_review_records", ["source_draft_id"])
    op.create_index("ix_human_review_records_result_draft_id", "human_review_records", ["result_draft_id"])
    op.create_index("ix_human_review_records_quality_review_id", "human_review_records", ["quality_review_id"])
    op.create_index("ix_human_review_records_status", "human_review_records", ["status"])
    op.create_index("ix_human_review_records_revision_mode", "human_review_records", ["revision_mode"])


def downgrade() -> None:
    op.drop_index("ix_human_review_records_revision_mode", table_name="human_review_records")
    op.drop_index("ix_human_review_records_status", table_name="human_review_records")
    op.drop_index("ix_human_review_records_quality_review_id", table_name="human_review_records")
    op.drop_index("ix_human_review_records_result_draft_id", table_name="human_review_records")
    op.drop_index("ix_human_review_records_source_draft_id", table_name="human_review_records")
    op.drop_index("ix_human_review_records_task_id", table_name="human_review_records")
    op.drop_table("human_review_records")

    bind = op.get_bind()
    postgresql.ENUM(name="human_review_revision_mode").drop(bind, checkfirst=True)
    postgresql.ENUM(name="human_review_status").drop(bind, checkfirst=True)
