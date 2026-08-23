from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import SQLiteFriendlyJSONB


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class KnowledgeGraph(Base):
    __tablename__ = "knowledge_graphs"
    __table_args__ = (
        Index("ix_knowledge_graphs_task_draft_created_at", "task_id", "draft_id", "created_at"),
        Index("ix_knowledge_graphs_fingerprint", "graph_fingerprint"),
    )

    graph_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False)
    snapshot_artifact_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspace_artifacts.artifact_id", ondelete="SET NULL"),
        nullable=True,
    )
    draft_version: Mapped[int] = mapped_column(Integer, nullable=False)
    graph_version: Mapped[str] = mapped_column(String(64), nullable=False)
    graph_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    enrichment_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    warnings: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    summary: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="knowledge_graphs")
    task: Mapped["ResearchTask"] = relationship(back_populates="knowledge_graphs")
    draft: Mapped["ReportDraft"] = relationship(back_populates="knowledge_graphs")
    snapshot_artifact: Mapped["WorkspaceArtifact | None"] = relationship()
    nodes: Mapped[list["KnowledgeGraphNodeRecord"]] = relationship(
        back_populates="graph",
        cascade="all, delete-orphan",
        order_by="KnowledgeGraphNodeRecord.node_key",
    )
    edges: Mapped[list["KnowledgeGraphEdgeRecord"]] = relationship(
        back_populates="graph",
        cascade="all, delete-orphan",
        order_by="KnowledgeGraphEdgeRecord.edge_key",
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("warnings", empty_list())
        kwargs.setdefault("summary", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


class KnowledgeGraphNodeRecord(Base):
    __tablename__ = "knowledge_graph_nodes"
    __table_args__ = (UniqueConstraint("graph_id", "node_key", name="uq_knowledge_graph_nodes_graph_key"),)

    graph_node_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    graph_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_graphs.graph_id", ondelete="CASCADE"), nullable=False)
    node_key: Mapped[str] = mapped_column(String(512), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(512))
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(2000), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    score: Mapped[int | None] = mapped_column(Integer)
    group_name: Mapped[str | None] = mapped_column("group", String(255))
    aliases: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    provenance: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    node_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    graph: Mapped["KnowledgeGraph"] = relationship(back_populates="nodes")

    def __init__(self, **kwargs):
        kwargs.setdefault("aliases", empty_list())
        kwargs.setdefault("provenance", empty_list())
        kwargs.setdefault("node_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


class KnowledgeGraphEdgeRecord(Base):
    __tablename__ = "knowledge_graph_edges"
    __table_args__ = (UniqueConstraint("graph_id", "edge_key", name="uq_knowledge_graph_edges_graph_key"),)

    graph_edge_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    graph_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_graphs.graph_id", ondelete="CASCADE"), nullable=False)
    edge_key: Mapped[str] = mapped_column(String(768), nullable=False)
    source_node_key: Mapped[str] = mapped_column(String(512), nullable=False)
    target_node_key: Mapped[str] = mapped_column(String(512), nullable=False)
    edge_type: Mapped[str] = mapped_column(String(96), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    score: Mapped[int | None] = mapped_column(Integer)
    edge_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    graph: Mapped["KnowledgeGraph"] = relationship(back_populates="edges")

    def __init__(self, **kwargs):
        kwargs.setdefault("edge_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.workspace_artifact import WorkspaceArtifact
