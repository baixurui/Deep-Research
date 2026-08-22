from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_evidence"
down_revision = "0002_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    evidence_type = postgresql.ENUM("claim", "metric", "table_row", "quote", name="evidence_type", create_type=False)
    evidence_status = postgresql.ENUM("extracted", "needs_review", "approved", "rejected", name="evidence_status", create_type=False)
    evidence_type.create(bind, checkfirst=True)
    evidence_status.create(bind, checkfirst=True)

    op.create_table(
        "evidence",
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sources.source_id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_type", evidence_type, nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("metric_name", sa.String(length=255), nullable=True),
        sa.Column("value_text", sa.String(length=255), nullable=True),
        sa.Column("numeric_value", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=True),
        sa.Column("region", sa.String(length=255), nullable=True),
        sa.Column("time_range", sa.String(length=255), nullable=True),
        sa.Column("source_location", sa.String(length=255), nullable=True),
        sa.Column("confidence_score", sa.Integer(), server_default="70", nullable=False),
        sa.Column("status", evidence_status, nullable=False),
        sa.Column("fingerprint", sa.String(length=128), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("source_id", "fingerprint", name="uq_evidence_source_fingerprint"),
    )
    op.create_index("ix_evidence_task_id", "evidence", ["task_id"])
    op.create_index("ix_evidence_source_id", "evidence", ["source_id"])
    op.create_index("ix_evidence_status", "evidence", ["status"])
    op.create_index("ix_evidence_subject", "evidence", ["subject"])


def downgrade() -> None:
    op.drop_index("ix_evidence_subject", table_name="evidence")
    op.drop_index("ix_evidence_status", table_name="evidence")
    op.drop_index("ix_evidence_source_id", table_name="evidence")
    op.drop_index("ix_evidence_task_id", table_name="evidence")
    op.drop_table("evidence")

    bind = op.get_bind()
    postgresql.ENUM(name="evidence_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="evidence_type").drop(bind, checkfirst=True)
