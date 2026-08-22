from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0009_source_discovery"
down_revision = "0008_export_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    provider = postgresql.ENUM("bocha", name="source_discovery_provider", create_type=False)
    run_status = postgresql.ENUM("completed", "failed", name="source_discovery_run_status", create_type=False)
    candidate_status = postgresql.ENUM(
        "candidate",
        "imported",
        "duplicate",
        "blocked",
        "failed",
        "skipped",
        name="source_discovery_candidate_status",
        create_type=False,
    )
    provider.create(bind, checkfirst=True)
    run_status.create(bind, checkfirst=True)
    candidate_status.create(bind, checkfirst=True)

    op.create_table(
        "source_discovery_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", provider, nullable=False),
        sa.Column("status", run_status, nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("freshness", sa.String(length=64)),
        sa.Column("requested_count", sa.Integer(), nullable=False),
        sa.Column("returned_count", sa.Integer(), nullable=False),
        sa.Column("imported_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("search_summary", sa.Text()),
        sa.Column("raw_response", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_source_discovery_runs_task_id", "source_discovery_runs", ["task_id"])
    op.create_index("ix_source_discovery_runs_workspace_id", "source_discovery_runs", ["workspace_id"])
    op.create_index("ix_source_discovery_runs_provider", "source_discovery_runs", ["provider"])
    op.create_index("ix_source_discovery_runs_status", "source_discovery_runs", ["status"])

    op.create_table(
        "source_discovery_candidates",
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("source_discovery_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sources.source_id", ondelete="SET NULL")),
        sa.Column("status", candidate_status, nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("normalized_url", sa.String(length=2000), nullable=False),
        sa.Column("site_name", sa.String(length=255)),
        sa.Column("snippet", sa.Text()),
        sa.Column("summary", sa.Text()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("source_tier_hint", sa.String(length=32), nullable=False),
        sa.Column("license_status_hint", sa.String(length=32), nullable=False),
        sa.Column("import_error", sa.Text()),
        sa.Column("raw_candidate", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("task_id", "normalized_url", name="uq_source_discovery_candidates_task_normalized_url"),
    )
    op.create_index("ix_source_discovery_candidates_run_id", "source_discovery_candidates", ["run_id"])
    op.create_index("ix_source_discovery_candidates_task_id", "source_discovery_candidates", ["task_id"])
    op.create_index("ix_source_discovery_candidates_workspace_id", "source_discovery_candidates", ["workspace_id"])
    op.create_index("ix_source_discovery_candidates_source_id", "source_discovery_candidates", ["source_id"])
    op.create_index("ix_source_discovery_candidates_status", "source_discovery_candidates", ["status"])
    op.create_index("ix_source_discovery_candidates_normalized_url", "source_discovery_candidates", ["normalized_url"])


def downgrade() -> None:
    op.drop_index("ix_source_discovery_candidates_normalized_url", table_name="source_discovery_candidates")
    op.drop_index("ix_source_discovery_candidates_status", table_name="source_discovery_candidates")
    op.drop_index("ix_source_discovery_candidates_source_id", table_name="source_discovery_candidates")
    op.drop_index("ix_source_discovery_candidates_workspace_id", table_name="source_discovery_candidates")
    op.drop_index("ix_source_discovery_candidates_task_id", table_name="source_discovery_candidates")
    op.drop_index("ix_source_discovery_candidates_run_id", table_name="source_discovery_candidates")
    op.drop_table("source_discovery_candidates")

    op.drop_index("ix_source_discovery_runs_status", table_name="source_discovery_runs")
    op.drop_index("ix_source_discovery_runs_provider", table_name="source_discovery_runs")
    op.drop_index("ix_source_discovery_runs_workspace_id", table_name="source_discovery_runs")
    op.drop_index("ix_source_discovery_runs_task_id", table_name="source_discovery_runs")
    op.drop_table("source_discovery_runs")

    bind = op.get_bind()
    postgresql.ENUM(name="source_discovery_candidate_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="source_discovery_run_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="source_discovery_provider").drop(bind, checkfirst=True)
