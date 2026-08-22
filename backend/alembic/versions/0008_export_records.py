from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008_export_records"
down_revision = "0007_human_review_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    export_status = postgresql.ENUM(
        "ready",
        "failed",
        name="export_status",
        create_type=False,
    )
    export_format = postgresql.ENUM(
        "markdown_zip",
        name="export_format",
        create_type=False,
    )
    export_status.create(bind, checkfirst=True)
    export_format.create(bind, checkfirst=True)

    op.create_table(
        "export_records",
        sa.Column("export_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("draft_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False),
        sa.Column("quality_review_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("review_records.review_id", ondelete="SET NULL")),
        sa.Column("human_review_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("human_review_records.revision_id", ondelete="SET NULL")),
        sa.Column("status", export_status, nullable=False),
        sa.Column("export_format", export_format, nullable=False),
        sa.Column("package_path", sa.Text()),
        sa.Column("package_size_bytes", sa.Integer(), nullable=False),
        sa.Column("package_checksum", sa.String(length=64)),
        sa.Column("manifest", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("included_artifacts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_export_records_task_id", "export_records", ["task_id"])
    op.create_index("ix_export_records_workspace_id", "export_records", ["workspace_id"])
    op.create_index("ix_export_records_draft_id", "export_records", ["draft_id"])
    op.create_index("ix_export_records_quality_review_id", "export_records", ["quality_review_id"])
    op.create_index("ix_export_records_human_review_id", "export_records", ["human_review_id"])
    op.create_index("ix_export_records_status", "export_records", ["status"])
    op.create_index("ix_export_records_export_format", "export_records", ["export_format"])


def downgrade() -> None:
    op.drop_index("ix_export_records_export_format", table_name="export_records")
    op.drop_index("ix_export_records_status", table_name="export_records")
    op.drop_index("ix_export_records_human_review_id", table_name="export_records")
    op.drop_index("ix_export_records_quality_review_id", table_name="export_records")
    op.drop_index("ix_export_records_draft_id", table_name="export_records")
    op.drop_index("ix_export_records_workspace_id", table_name="export_records")
    op.drop_index("ix_export_records_task_id", table_name="export_records")
    op.drop_table("export_records")

    bind = op.get_bind()
    postgresql.ENUM(name="export_format").drop(bind, checkfirst=True)
    postgresql.ENUM(name="export_status").drop(bind, checkfirst=True)
