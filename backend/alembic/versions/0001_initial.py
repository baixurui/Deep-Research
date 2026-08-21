from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    task_status = postgresql.ENUM(
        "created",
        "planning",
        "waiting_confirmation",
        "ready_for_ingestion",
        "workspace_init_failed",
        "needs_human_clarification",
        "blocked_by_missing_input",
        "cancelled",
        name="task_status",
        create_type=False,
    )
    workspace_pool_status = postgresql.ENUM(
        "empty",
        "ready",
        "active",
        "blocked",
        name="workspace_pool_status",
        create_type=False,
    )
    workspace_init_status = postgresql.ENUM("pending", "initializing", "ready", "failed", name="workspace_init_status", create_type=False)
    plan_status = postgresql.ENUM(
        "draft",
        "waiting_confirmation",
        "confirmed",
        "modified",
        "terminated",
        "needs_human_clarification",
        "blocked_by_missing_input",
        name="plan_status",
        create_type=False,
    )
    confirmation_action = postgresql.ENUM("confirm", "modify", "terminate", name="confirmation_action", create_type=False)
    agent_run_status = postgresql.ENUM("pending", "running", "succeeded", "failed", "cancelled", name="agent_run_status", create_type=False)
    workspace_artifact_status = postgresql.ENUM("draft", "ready", "archived", name="workspace_artifact_status", create_type=False)

    bind = op.get_bind()
    task_status.create(bind, checkfirst=True)
    workspace_pool_status.create(bind, checkfirst=True)
    workspace_init_status.create(bind, checkfirst=True)
    plan_status.create(bind, checkfirst=True)
    confirmation_action.create(bind, checkfirst=True)
    agent_run_status.create(bind, checkfirst=True)
    workspace_artifact_status.create(bind, checkfirst=True)

    op.create_table(
        "research_tasks",
        sa.Column("task_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("industry_name", sa.String(length=255), nullable=False),
        sa.Column("region", sa.String(length=255), nullable=False),
        sa.Column("time_range", sa.String(length=255), nullable=False),
        sa.Column("research_goal", sa.String(length=2000), nullable=False),
        sa.Column("target_audience", sa.String(length=255), nullable=False),
        sa.Column("exclusion_scope", sa.String(length=2000), nullable=False),
        sa.Column("status", task_status, nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "shared_workspaces",
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("pool_statuses", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_pool_status", workspace_pool_status, nullable=False),
        sa.Column("evidence_pool_status", workspace_pool_status, nullable=False),
        sa.Column("draft_pool_status", workspace_pool_status, nullable=False),
        sa.Column("chart_pool_status", workspace_pool_status, nullable=False),
        sa.Column("review_record_status", workspace_pool_status, nullable=False),
        sa.Column("init_status", workspace_init_status, nullable=False),
        sa.Column("failure_reason", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "research_plans",
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("hypotheses", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("outline", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("agent_split", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("stage_plan", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", plan_status, nullable=False),
        sa.Column("handoff_to", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "plan_confirmations",
        sa.Column("confirmation_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_plans.plan_id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", confirmation_action, nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("confirmed_by", sa.String(length=255), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "agent_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(length=255), nullable=False),
        sa.Column("input_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("output_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", agent_run_status, nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("handoff_to", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "workspace_artifacts",
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("artifact_type", sa.String(length=255), nullable=False),
        sa.Column("owner_agent_id", sa.String(length=255), nullable=True),
        sa.Column("status", workspace_artifact_status, nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "operation_logs",
        sa.Column("log_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column("target_type", sa.String(length=255), nullable=False),
        sa.Column("target_id", sa.String(length=255), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("operation_logs")
    op.drop_table("workspace_artifacts")
    op.drop_table("agent_runs")
    op.drop_table("plan_confirmations")
    op.drop_table("research_plans")
    op.drop_table("shared_workspaces")
    op.drop_table("research_tasks")
