from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_sources"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE task_status ADD VALUE IF NOT EXISTS 'ingesting'")

    source_type = postgresql.ENUM(
        "url",
        "whitelist",
        "file",
        "official_api",
        "authorized_database",
        name="source_type",
        create_type=False,
    )
    license_status = postgresql.ENUM(
        "public",
        "authorized",
        "user_uploaded",
        "unknown",
        "restricted",
        name="license_status",
        create_type=False,
    )
    access_method = postgresql.ENUM("web_fetch", "upload", "api", "manual", "download", name="access_method", create_type=False)
    source_tier = postgresql.ENUM("tier_1", "tier_2", "tier_3", "tier_4", name="source_tier", create_type=False)
    source_status = postgresql.ENUM("pending", "processing", "ready", "duplicate", "blocked", "failed", name="source_status", create_type=False)

    source_type.create(bind, checkfirst=True)
    license_status.create(bind, checkfirst=True)
    access_method.create(bind, checkfirst=True)
    source_tier.create(bind, checkfirst=True)
    source_status.create(bind, checkfirst=True)

    op.create_table(
        "sources",
        sa.Column("source_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", source_type, nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("normalized_url", sa.String(length=2000), nullable=True),
        sa.Column("publisher", sa.String(length=255), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("latest_collected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("license_status", license_status, nullable=False),
        sa.Column("access_method", access_method, nullable=False),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.Column("tier", source_tier, nullable=False),
        sa.Column("status", source_status, nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("task_id", "normalized_url", name="uq_sources_task_normalized_url"),
        sa.UniqueConstraint("task_id", "checksum", name="uq_sources_task_checksum"),
    )
    op.create_index("ix_sources_task_id", "sources", ["task_id"])
    op.create_index("ix_sources_workspace_id", "sources", ["workspace_id"])
    op.create_index("ix_sources_status", "sources", ["status"])


def downgrade() -> None:
    op.drop_index("ix_sources_status", table_name="sources")
    op.drop_index("ix_sources_workspace_id", table_name="sources")
    op.drop_index("ix_sources_task_id", table_name="sources")
    op.drop_table("sources")

    bind = op.get_bind()
    postgresql.ENUM(name="source_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="source_tier").drop(bind, checkfirst=True)
    postgresql.ENUM(name="access_method").drop(bind, checkfirst=True)
    postgresql.ENUM(name="license_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="source_type").drop(bind, checkfirst=True)
