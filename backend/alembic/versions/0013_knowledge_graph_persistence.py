from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0013_knowledge_graph_persistence"
down_revision = "0012_report_template_key"
branch_labels = None
depends_on = None


def _types(bind):
    if bind.dialect.name == "postgresql":
        return (
            postgresql.UUID(as_uuid=True),
            postgresql.JSONB(astext_type=sa.Text()),
        )
    return sa.String(length=36), sa.JSON()


def upgrade() -> None:
    bind = op.get_bind()
    uuid_type, json_type = _types(bind)

    op.create_table(
        "knowledge_graphs",
        sa.Column("graph_id", uuid_type, primary_key=True),
        sa.Column("workspace_id", uuid_type, sa.ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", uuid_type, sa.ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False),
        sa.Column("draft_id", uuid_type, sa.ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_artifact_id", uuid_type, sa.ForeignKey("workspace_artifacts.artifact_id", ondelete="SET NULL"), nullable=True),
        sa.Column("draft_version", sa.Integer(), nullable=False),
        sa.Column("graph_version", sa.String(length=64), nullable=False),
        sa.Column("graph_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("enrichment_mode", sa.String(length=64), nullable=False),
        sa.Column("warnings", json_type, nullable=False),
        sa.Column("summary", json_type, nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index(
        "ix_knowledge_graphs_task_draft_created_at",
        "knowledge_graphs",
        ["task_id", "draft_id", "created_at"],
    )
    op.create_index("ix_knowledge_graphs_fingerprint", "knowledge_graphs", ["graph_fingerprint"])

    op.create_table(
        "knowledge_graph_nodes",
        sa.Column("graph_node_id", uuid_type, primary_key=True),
        sa.Column("graph_id", uuid_type, sa.ForeignKey("knowledge_graphs.graph_id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_key", sa.String(length=512), nullable=False),
        sa.Column("node_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=512), nullable=True),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=2000), nullable=False),
        sa.Column("subtitle", sa.String(length=2000), nullable=True),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("group", sa.String(length=255), nullable=True),
        sa.Column("aliases", json_type, nullable=False),
        sa.Column("provenance", json_type, nullable=False),
        sa.Column("metadata", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("graph_id", "node_key", name="uq_knowledge_graph_nodes_graph_key"),
    )
    op.create_index("ix_knowledge_graph_nodes_graph_id", "knowledge_graph_nodes", ["graph_id"])
    op.create_index("ix_knowledge_graph_nodes_node_type", "knowledge_graph_nodes", ["node_type"])

    op.create_table(
        "knowledge_graph_edges",
        sa.Column("graph_edge_id", uuid_type, primary_key=True),
        sa.Column("graph_id", uuid_type, sa.ForeignKey("knowledge_graphs.graph_id", ondelete="CASCADE"), nullable=False),
        sa.Column("edge_key", sa.String(length=768), nullable=False),
        sa.Column("source_node_key", sa.String(length=512), nullable=False),
        sa.Column("target_node_key", sa.String(length=512), nullable=False),
        sa.Column("edge_type", sa.String(length=96), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("metadata", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("graph_id", "edge_key", name="uq_knowledge_graph_edges_graph_key"),
    )
    op.create_index("ix_knowledge_graph_edges_graph_id", "knowledge_graph_edges", ["graph_id"])
    op.create_index("ix_knowledge_graph_edges_edge_type", "knowledge_graph_edges", ["edge_type"])


def downgrade() -> None:
    op.drop_index("ix_knowledge_graph_edges_edge_type", table_name="knowledge_graph_edges")
    op.drop_index("ix_knowledge_graph_edges_graph_id", table_name="knowledge_graph_edges")
    op.drop_table("knowledge_graph_edges")

    op.drop_index("ix_knowledge_graph_nodes_node_type", table_name="knowledge_graph_nodes")
    op.drop_index("ix_knowledge_graph_nodes_graph_id", table_name="knowledge_graph_nodes")
    op.drop_table("knowledge_graph_nodes")

    op.drop_index("ix_knowledge_graphs_fingerprint", table_name="knowledge_graphs")
    op.drop_index("ix_knowledge_graphs_task_draft_created_at", table_name="knowledge_graphs")
    op.drop_table("knowledge_graphs")
