from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.citation_trace import CitationTrace
from app.models.enums import WorkspaceArtifactStatus
from app.models.evidence import Evidence
from app.models.knowledge_graph import (
    KnowledgeGraph as KnowledgeGraphRecord,
    KnowledgeGraphEdgeRecord,
    KnowledgeGraphNodeRecord,
)
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.agent_run_service import AgentRunService
from app.services.evidence_map_service import EvidenceMapEdge, EvidenceMapNode, EvidenceMapResult, EvidenceMapService
from app.services.source_ingestion_service import resolve_storage_root

GRAPH_VERSION = "knowledge_graph_triples_v1"
GRAPH_ARTIFACT_TYPE = "knowledge_graph_snapshot"
GRAPH_STORAGE_DIRNAME = "knowledge-graphs"
MAX_ENTITY_PER_UNIT = 6
MAX_CO_OCCURRENCE_PER_UNIT = 10
CONTEXT_NODE_TYPES = {"task", "draft", "industry", "region", "time_range", "goal", "audience", "scope", "template"}
ENTITY_NODE_TYPES = {"entity", "company", "organization", "policy", "product", "indicator", "event", "concept"}
EXTRACTABLE_NODE_TYPES = {"claim", "evidence", "source", "section", "chart"} | CONTEXT_NODE_TYPES

ORG_SUFFIXES = (
    "公司",
    "集团",
    "银行",
    "证券",
    "科技",
    "能源",
    "汽车",
    "电池",
    "研究院",
    "协会",
    "委员会",
    "大学",
    "学院",
    "中心",
    "平台",
    "工厂",
    "有限公司",
    "股份有限公司",
    "控股",
)
POLICY_KEYWORDS = ("政策", "办法", "条例", "规划", "意见", "通知", "方案", "细则", "标准", "指引", "规定", "实施")
PRODUCT_KEYWORDS = ("产品", "平台", "系统", "芯片", "电池", "车型", "设备", "模块", "模型", "方案", "服务")
EVENT_KEYWORDS = ("发布", "成立", "投产", "融资", "并购", "上市", "签约", "扩产", "交付", "开工")
STOPWORDS = {
    "研究",
    "报告",
    "章节",
    "摘要",
    "结论",
    "数据",
    "证据",
    "来源",
    "行业",
    "市场",
    "竞争",
    "政策",
    "基础设施",
    "用户需求",
    "财务经营",
    "综合事实",
    "当前证据不足",
    "当前证据",
    "可用",
    "初稿",
    "图谱",
    "草稿",
    "图表",
}

NAME_PATTERNS = (
    re.compile(r"《([^》]{2,32})》"),
    re.compile(r"[“\"]([^”\"]{2,32})[”\"]"),
    re.compile(r"\b([A-Z][A-Z0-9\-]{1,16})\b"),
    re.compile(r"([\u4e00-\u9fff]{2,20}(?:公司|集团|银行|证券|科技|能源|汽车|电池|研究院|协会|委员会|大学|学院|中心|平台|工厂|有限公司|股份有限公司|控股))"),
    re.compile(r"([\u4e00-\u9fff]{2,12}(?:政策|办法|条例|规划|意见|通知|方案|细则|标准|指引|规定))"),
    re.compile(r"([A-Za-z][A-Za-z0-9\-/+.]{1,20})"),
)


@dataclass(frozen=True)
class KnowledgeGraphNode:
    node_id: str
    node_type: str
    entity_id: str | None
    label: str
    title: str
    subtitle: str | None
    status: str
    score: int | None
    group: str | None
    aliases: list[str]
    provenance: list[dict]
    metadata: dict


@dataclass(frozen=True)
class KnowledgeGraphEdge:
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str
    status: str
    label: str
    score: int | None
    metadata: dict


@dataclass(frozen=True)
class KnowledgeGraphTriple:
    triple_id: str
    subject_node_id: str
    subject_label: str
    subject_type: str
    predicate: str
    predicate_label: str
    object_node_id: str
    object_label: str
    object_type: str
    status: str
    score: int | None
    evidence_ids: list[str]
    source_ids: list[str]
    provenance: list[dict]
    metadata: dict


@dataclass(frozen=True)
class KnowledgeGraphResult:
    task_id: UUID
    draft_id: UUID
    graph_id: UUID | None
    draft_version: int
    report_template: str | None
    template_name: str | None
    graph_version: str
    graph_fingerprint: str
    generated_at: datetime
    enrichment_mode: str
    warnings: list[str]
    snapshot_artifact_id: UUID | None
    snapshot_path: str | None
    snapshot_svg_path: str | None
    nodes: list[KnowledgeGraphNode]
    edges: list[KnowledgeGraphEdge]
    triples: list[KnowledgeGraphTriple]
    summary: dict


@dataclass(frozen=True)
class KnowledgeGraphBuildResult:
    created: bool
    graph: KnowledgeGraphResult


@dataclass(frozen=True)
class GraphTextUnit:
    unit_id: str
    unit_type: str
    owner_node_id: str
    text: str
    evidence_ids: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    chart_id: str | None = None
    claim_id: str | None = None
    metadata: dict | None = None


@dataclass(frozen=True)
class EntityCandidate:
    name: str
    entity_type: str
    aliases: tuple[str, ...]
    score: int
    provenance: tuple[dict, ...]
    matched_text: str


class KnowledgeGraphError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class KnowledgeGraphService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_latest_graph(self, task_id: UUID) -> KnowledgeGraphResult:
        self._get_task(task_id)
        draft = self._latest_draft(task_id)
        if draft is None:
            raise KnowledgeGraphError("暂无报告初稿，请先生成报告初稿。", status_code=404)
        return self.get_graph(task_id, draft.draft_id)

    def get_graph(self, task_id: UUID, draft_id: UUID) -> KnowledgeGraphResult:
        task = self._get_task(task_id)
        draft = self._get_draft(task.task_id, draft_id)
        return self._attach_persisted_graph_info(self._build_graph(task, draft))

    def rebuild_graph(self, task_id: UUID, draft_id: UUID, *, created_by: str = "local-user", force: bool = False) -> KnowledgeGraphBuildResult:
        task = self._get_task(task_id)
        draft = self._get_draft(task.task_id, draft_id)
        graph = self._build_graph(task, draft)
        latest_artifact = self._latest_snapshot_artifact(task.task_id, draft.draft_id)

        if (
            latest_artifact is not None
            and not force
            and latest_artifact.artifact_metadata.get("graph_fingerprint") == graph.graph_fingerprint
            and self._snapshot_paths_exist(latest_artifact)
        ):
            persisted_graph = self._latest_persisted_graph(task.task_id, draft.draft_id, graph.graph_fingerprint)
            if persisted_graph is None:
                persisted_graph = self._write_persisted_graph(task, draft, graph, latest_artifact, created_by=created_by)
                self.session.commit()
            return KnowledgeGraphBuildResult(
                created=False,
                graph=replace(
                    self._attach_snapshot_info(graph, latest_artifact),
                    graph_id=persisted_graph.graph_id,
                ),
            )

        artifact = self._write_snapshot_artifact(task, draft, graph, created_by=created_by)
        persisted_graph = self._write_persisted_graph(task, draft, graph, artifact, created_by=created_by)
        self._write_operation_log(task, draft, graph, artifact, created_by)
        AgentRunService(self.session).record(
            task=task,
            agent_id="DataAnalyst",
            input_summary={
                "action": "knowledge_graph_rebuild",
                "task_id": str(task.task_id),
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "force": force,
                "created_by": created_by,
            },
            output_summary={
                "action": "knowledge_graph_rebuild",
                "created": True,
                "graph_version": graph.graph_version,
                "graph_fingerprint": graph.graph_fingerprint,
                "node_count": graph.summary["node_count"],
                "edge_count": graph.summary["edge_count"],
                "triple_count": graph.summary["triple_count"],
                "entity_count": graph.summary["entity_count"],
                "relation_count": graph.summary["relation_count"],
                "artifact_id": str(artifact.artifact_id),
            },
            status="succeeded",
            handoff_to="CriticMaster",
        )
        self.session.commit()
        return KnowledgeGraphBuildResult(
            created=True,
            graph=replace(self._attach_snapshot_info(graph, artifact), graph_id=persisted_graph.graph_id),
        )

    def _build_graph(self, task: ResearchTask, draft: ReportDraft) -> KnowledgeGraphResult:
        base_map = EvidenceMapService(self.session).get_map(task.task_id, draft.draft_id)
        traces = self._load_traces(draft.draft_id)
        evidence_by_id = self._load_evidence(draft)
        source_by_id = self._load_sources(evidence_by_id.values(), traces)

        builder = KnowledgeGraphBuilder(
            task=task,
            draft=draft,
            base_map=base_map,
            traces=traces,
            evidence_by_id=evidence_by_id,
            source_by_id=source_by_id,
        )
        graph = builder.build()
        return replace(graph, graph_fingerprint=stable_graph_fingerprint(graph))

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise KnowledgeGraphError("Research task not found", status_code=404)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise KnowledgeGraphError("知识图谱初稿不存在。", status_code=404)
        return draft

    def _latest_draft(self, task_id: UUID) -> ReportDraft | None:
        return self.session.scalars(select(ReportDraft).where(ReportDraft.task_id == task_id).order_by(desc(ReportDraft.version))).first()

    def _load_traces(self, draft_id: UUID) -> list[CitationTrace]:
        return list(
            self.session.scalars(
                select(CitationTrace).where(CitationTrace.draft_id == draft_id).order_by(CitationTrace.sort_order, CitationTrace.citation_label)
            ).all()
        )

    def _load_evidence(self, draft: ReportDraft) -> dict[str, Evidence]:
        evidence_ids: set[str] = {str(evidence_id) for evidence_id in draft.evidence_ids}
        for section in draft.sections:
            evidence_ids.update(str(evidence_id) for evidence_id in section.get("evidence_ids", []))
            for claim in section.get("claims", []):
                evidence_ids.update(str(evidence_id) for evidence_id in claim.get("evidence_ids", []))
        valid_ids = [UUID(evidence_id) for evidence_id in evidence_ids if is_uuid(evidence_id)]
        if not valid_ids:
            return {}
        evidence = self.session.scalars(select(Evidence).where(Evidence.task_id == draft.task_id, Evidence.evidence_id.in_(valid_ids))).all()
        return {str(item.evidence_id): item for item in evidence}

    def _load_sources(self, evidence_items, traces: list[CitationTrace]) -> dict[str, Source]:
        source_ids = {str(item.source_id) for item in evidence_items if item.source_id is not None}
        source_ids.update(str(trace.source_id) for trace in traces if trace.source_id is not None)
        valid_ids = [UUID(source_id) for source_id in source_ids if is_uuid(source_id)]
        if not valid_ids:
            return {}
        sources = self.session.scalars(select(Source).where(Source.source_id.in_(valid_ids))).all()
        return {str(item.source_id): item for item in sources}

    def _latest_snapshot_artifact(self, task_id: UUID, draft_id: UUID) -> WorkspaceArtifact | None:
        statement = (
            select(WorkspaceArtifact)
            .where(WorkspaceArtifact.task_id == task_id, WorkspaceArtifact.artifact_type == GRAPH_ARTIFACT_TYPE)
            .order_by(desc(WorkspaceArtifact.created_at), desc(WorkspaceArtifact.artifact_id))
        )
        for artifact in self.session.scalars(statement).all():
            if artifact.artifact_metadata.get("draft_id") == str(draft_id):
                return artifact
        return None

    def _snapshot_paths_exist(self, artifact: WorkspaceArtifact) -> bool:
        snapshot_path = Path(str(artifact.artifact_metadata.get("snapshot_path") or ""))
        svg_path = Path(str(artifact.artifact_metadata.get("snapshot_svg_path") or ""))
        return snapshot_path.exists() and svg_path.exists()

    def _latest_persisted_graph(self, task_id: UUID, draft_id: UUID, graph_fingerprint: str) -> KnowledgeGraphRecord | None:
        return self.session.scalars(
            select(KnowledgeGraphRecord)
            .where(
                KnowledgeGraphRecord.task_id == task_id,
                KnowledgeGraphRecord.draft_id == draft_id,
                KnowledgeGraphRecord.graph_fingerprint == graph_fingerprint,
            )
            .order_by(desc(KnowledgeGraphRecord.created_at), desc(KnowledgeGraphRecord.graph_id))
        ).first()

    def _attach_persisted_graph_info(self, graph: KnowledgeGraphResult) -> KnowledgeGraphResult:
        persisted_graph = self._latest_persisted_graph(graph.task_id, graph.draft_id, graph.graph_fingerprint)
        if persisted_graph is None:
            return graph
        result = replace(graph, graph_id=persisted_graph.graph_id)
        if persisted_graph.snapshot_artifact is not None:
            result = self._attach_snapshot_info(result, persisted_graph.snapshot_artifact)
        return result

    def _write_snapshot_artifact(self, task: ResearchTask, draft: ReportDraft, graph: KnowledgeGraphResult, *, created_by: str) -> WorkspaceArtifact:
        storage_root = resolve_storage_root() / GRAPH_STORAGE_DIRNAME / str(task.task_id)
        storage_root.mkdir(parents=True, exist_ok=True)
        short_hash = graph.graph_fingerprint[:12]
        json_path = storage_root / f"draft-v{draft.version}-{short_hash}.json"
        svg_path = storage_root / f"draft-v{draft.version}-{short_hash}.svg"

        snapshot_data = knowledge_graph_snapshot(graph)
        json_path.write_text(json_dump(snapshot_data), encoding="utf-8")
        svg_path.write_text(build_knowledge_graph_svg(graph), encoding="utf-8")

        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type=GRAPH_ARTIFACT_TYPE,
            owner_agent_id="DataAnalyst",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "graph_version": graph.graph_version,
                "graph_fingerprint": graph.graph_fingerprint,
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "report_template": graph.report_template,
                "template_name": graph.template_name,
                "node_count": graph.summary["node_count"],
                "edge_count": graph.summary["edge_count"],
                "triple_count": graph.summary["triple_count"],
                "entity_count": graph.summary["entity_count"],
                "relation_count": graph.summary["relation_count"],
                "chart_count": graph.summary["chart_count"],
                "snapshot_path": str(json_path),
                "snapshot_svg_path": str(svg_path),
                "created_by": created_by,
                "generated_at": graph.generated_at.isoformat(),
            },
        )
        self.session.add(artifact)
        self.session.flush()

        graph = replace(
            graph,
            snapshot_artifact_id=artifact.artifact_id,
            snapshot_path=str(json_path),
            snapshot_svg_path=str(svg_path),
        )
        return artifact

    def _attach_snapshot_info(self, graph: KnowledgeGraphResult, artifact: WorkspaceArtifact) -> KnowledgeGraphResult:
        return replace(
            graph,
            snapshot_artifact_id=artifact.artifact_id,
            snapshot_path=str(artifact.artifact_metadata.get("snapshot_path") or ""),
            snapshot_svg_path=str(artifact.artifact_metadata.get("snapshot_svg_path") or ""),
        )

    def _write_persisted_graph(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        graph: KnowledgeGraphResult,
        artifact: WorkspaceArtifact,
        *,
        created_by: str,
    ) -> KnowledgeGraphRecord:
        persisted_graph = KnowledgeGraphRecord(
            workspace=task.workspace,
            task=task,
            draft=draft,
            snapshot_artifact_id=artifact.artifact_id,
            draft_version=graph.draft_version,
            graph_version=graph.graph_version,
            graph_fingerprint=graph.graph_fingerprint,
            generated_at=graph.generated_at,
            enrichment_mode=graph.enrichment_mode,
            warnings=list(graph.warnings),
            summary=dict(graph.summary),
            created_by=created_by,
        )
        self.session.add(persisted_graph)
        self.session.flush()

        self.session.add_all(
            [
                KnowledgeGraphNodeRecord(
                    graph=persisted_graph,
                    node_key=node.node_id,
                    node_type=node.node_type,
                    entity_id=node.entity_id,
                    label=node.label,
                    title=node.title,
                    subtitle=node.subtitle,
                    status=node.status,
                    score=node.score,
                    group_name=node.group,
                    aliases=list(node.aliases),
                    provenance=[dict(item) for item in node.provenance],
                    node_metadata=dict(node.metadata),
                )
                for node in graph.nodes
            ]
        )
        self.session.add_all(
            [
                KnowledgeGraphEdgeRecord(
                    graph=persisted_graph,
                    edge_key=edge.edge_id,
                    source_node_key=edge.source_node_id,
                    target_node_key=edge.target_node_id,
                    edge_type=edge.edge_type,
                    status=edge.status,
                    label=edge.label,
                    score=edge.score,
                    edge_metadata=dict(edge.metadata),
                )
                for edge in graph.edges
            ]
        )
        self.session.flush()
        return persisted_graph

    def _write_operation_log(self, task: ResearchTask, draft: ReportDraft, graph: KnowledgeGraphResult, artifact: WorkspaceArtifact, created_by: str) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=created_by,
                action="knowledge_graph_rebuilt",
                target_type="report_draft",
                target_id=str(draft.draft_id),
                details={
                    "artifact_id": str(artifact.artifact_id),
                    "draft_version": draft.version,
                    "graph_version": graph.graph_version,
                    "graph_fingerprint": graph.graph_fingerprint,
                    "node_count": graph.summary["node_count"],
                    "edge_count": graph.summary["edge_count"],
                    "entity_count": graph.summary["entity_count"],
                    "relation_count": graph.summary["relation_count"],
                    "chart_count": graph.summary["chart_count"],
                },
            )
        )


class KnowledgeGraphBuilder:
    def __init__(
        self,
        *,
        task: ResearchTask,
        draft: ReportDraft,
        base_map: EvidenceMapResult,
        traces: list[CitationTrace],
        evidence_by_id: dict[str, Evidence],
        source_by_id: dict[str, Source],
    ) -> None:
        self.task = task
        self.draft = draft
        self.base_map = base_map
        self.traces = traces
        self.evidence_by_id = evidence_by_id
        self.source_by_id = source_by_id
        self.nodes: dict[str, dict] = {}
        self.edges: dict[str, dict] = {}
        self.warnings: list[str] = []
        self.entity_provenance: dict[str, list[dict]] = defaultdict(list)
        self.entity_labels: dict[str, str] = {}
        self.entity_types: dict[str, str] = {}
        self.unit_entities: dict[str, list[str]] = defaultdict(list)

    def build(self) -> KnowledgeGraphResult:
        self._add_task_node()
        self._add_context_nodes()
        self._add_draft_node()
        self._add_base_map()
        self._add_chart_nodes()
        self._add_subject_concept_nodes()
        self._add_graph_text_entities()
        self._add_entity_cooccurrence_edges()

        nodes, edges = self._finalize_nodes_and_edges()
        triples = build_triples(nodes, edges)
        summary = summarize_graph(nodes, edges, triples)
        generated_at = datetime.now(timezone.utc)
        return KnowledgeGraphResult(
            task_id=self.task.task_id,
            draft_id=self.draft.draft_id,
            graph_id=None,
            draft_version=self.draft.version,
            report_template=read_optional_string(self.draft.draft_metadata.get("report_template")),
            template_name=read_optional_string(self.draft.draft_metadata.get("template_name")),
            graph_version=GRAPH_VERSION,
            graph_fingerprint="",
            generated_at=generated_at,
            enrichment_mode="rule_based",
            warnings=list(dict.fromkeys(self.warnings)),
            snapshot_artifact_id=None,
            snapshot_path=None,
            snapshot_svg_path=None,
            nodes=nodes,
            edges=edges,
            triples=triples,
            summary=summary,
        )

    def _add_task_node(self) -> None:
        self.add_node(
            KnowledgeGraphNode(
                node_id=f"task:{self.task.task_id}",
                node_type="task",
                entity_id=str(self.task.task_id),
                label="任务",
                title=self.task.industry_name,
                subtitle=f"{self.task.region} · {self.task.time_range}",
                status=str(self.task.status.value if hasattr(self.task.status, "value") else self.task.status),
                score=None,
                group="task",
                aliases=[self.task.industry_name],
                provenance=[{"unit_type": "task", "unit_id": str(self.task.task_id), "relation_type": "graph_root"}],
                metadata={
                    "industry_name": self.task.industry_name,
                    "region": self.task.region,
                    "time_range": self.task.time_range,
                    "research_goal": self.task.research_goal,
                    "target_audience": self.task.target_audience,
                    "exclusion_scope": self.task.exclusion_scope,
                },
            )
        )

    def _add_context_nodes(self) -> None:
        context_nodes = [
            ("industry", self.task.industry_name, "研究对象", "task_industry"),
            ("region", self.task.region, "地区", "task_region"),
            ("time_range", self.task.time_range, "时间范围", "task_time_range"),
            ("goal", self.task.research_goal, "研究目标", "task_goal"),
            ("audience", self.task.target_audience, "目标读者", "task_audience"),
            ("scope", self.task.exclusion_scope, "排除范围", "task_scope"),
        ]
        for node_type, value, label, relation_type in context_nodes:
            node_id = f"{node_type}:{normalize_name(value)}"
            self.add_node(
                KnowledgeGraphNode(
                    node_id=node_id,
                    node_type=node_type,
                    entity_id=value,
                    label=label,
                    title=value,
                    subtitle=None,
                    status="active",
                    score=100,
                    group="context",
                    aliases=unique_strings([value]),
                    provenance=[{"unit_type": "task", "unit_id": str(self.task.task_id), "relation_type": relation_type}],
                    metadata={"source": "task"},
                )
            )
            self.add_edge(
                KnowledgeGraphEdge(
                    edge_id=f"task_context:{self.task.task_id}:{node_type}:{normalize_name(value)}",
                    source_node_id=f"task:{self.task.task_id}",
                    target_node_id=node_id,
                    edge_type="task_context",
                    status="derived",
                    label=label,
                    score=100,
                    metadata={"relation_type": relation_type},
                )
            )

    def _add_draft_node(self) -> None:
        self.add_node(
            KnowledgeGraphNode(
                node_id=f"draft:{self.draft.draft_id}",
                node_type="draft",
                entity_id=str(self.draft.draft_id),
                label=f"v{self.draft.version}",
                title=self.draft.title,
                subtitle=f"{len(self.draft.sections)} 章 · {len(self.draft.chart_suggestions)} 张图",
                status=str(self.draft.status.value if hasattr(self.draft.status, "value") else self.draft.status),
                score=None,
                group="draft",
                aliases=[self.draft.title],
                provenance=[{"unit_type": "draft", "unit_id": str(self.draft.draft_id), "relation_type": "graph_snapshot"}],
                metadata={
                    "version": self.draft.version,
                    "status": str(self.draft.status.value if hasattr(self.draft.status, "value") else self.draft.status),
                    "section_count": len(self.draft.sections),
                    "chart_count": len(self.draft.chart_suggestions),
                },
            )
        )
        self.add_edge(
            KnowledgeGraphEdge(
                edge_id=f"task_draft:{self.task.task_id}:{self.draft.draft_id}",
                source_node_id=f"task:{self.task.task_id}",
                target_node_id=f"draft:{self.draft.draft_id}",
                edge_type="task_draft",
                status="derived",
                label="草稿",
                score=100,
                metadata={"draft_version": self.draft.version},
            )
        )

    def _add_base_map(self) -> None:
        for node in self.base_map.nodes:
            self.add_node(convert_base_node(node))
        for edge in self.base_map.edges:
            self.add_edge(convert_base_edge(edge))
        self.add_edge(
            KnowledgeGraphEdge(
                edge_id=f"draft_base_map:{self.draft.draft_id}",
                source_node_id=f"draft:{self.draft.draft_id}",
                target_node_id=f"section:{self.base_map.nodes[0].entity_id}" if self.base_map.nodes else f"draft:{self.draft.draft_id}",
                edge_type="draft_base_map",
                status="derived",
                label="初稿投影",
                score=100,
                metadata={"base_map": True},
            )
        )

    def _add_chart_nodes(self) -> None:
        for index, chart in enumerate(self.draft.chart_suggestions, start=1):
            chart_id = str(chart.get("chart_id") or f"chart-{index}")
            node_id = f"chart:{chart_id}"
            evidence_ids = [str(evidence_id) for evidence_id in chart.get("evidence_ids", [])]
            title = str(chart.get("title") or chart_id)
            chart_type = str(chart.get("chart_type") or "chart")
            status = str(chart.get("status") or "draft")
            data_points = chart.get("data_points") or []
            interpretation = chart.get("interpretation") or {}
            self.add_node(
                KnowledgeGraphNode(
                    node_id=node_id,
                    node_type="chart",
                    entity_id=chart_id,
                    label=chart_type,
                    title=title,
                    subtitle=str(chart.get("description") or status),
                    status=status,
                    score=read_optional_int(chart.get("edit_revision")) or len(evidence_ids) * 10 + len(data_points),
                    group="chart",
                    aliases=unique_strings([title, chart_id]),
                    provenance=[{"unit_type": "chart", "unit_id": chart_id, "relation_type": "chart_asset"}],
                    metadata={
                        "chart_id": chart_id,
                        "chart_type": chart_type,
                        "status": status,
                        "description": chart.get("description"),
                        "unit": chart.get("unit"),
                        "region": chart.get("region"),
                        "time_range": chart.get("time_range"),
                        "report_template": chart.get("report_template"),
                        "evidence_ids": evidence_ids,
                        "data_point_count": len(data_points),
                        "interpretation_summary": interpretation.get("summary"),
                        "asset_path": chart.get("asset_path"),
                        "data_path": chart.get("data_path"),
                        "generated_at": chart.get("generated_at"),
                    },
                )
            )
            self.add_edge(
                KnowledgeGraphEdge(
                    edge_id=f"draft_chart:{self.draft.draft_id}:{chart_id}",
                    source_node_id=f"draft:{self.draft.draft_id}",
                    target_node_id=node_id,
                    edge_type="draft_chart",
                    status="derived",
                    label="图表",
                    score=len(evidence_ids) * 10 + len(data_points),
                    metadata={"chart_id": chart_id},
                )
            )
            for evidence_id in evidence_ids:
                if f"evidence:{evidence_id}" not in self.node_ids:
                    continue
                self.add_edge(
                    KnowledgeGraphEdge(
                        edge_id=f"chart_evidence:{chart_id}:{evidence_id}",
                        source_node_id=node_id,
                        target_node_id=f"evidence:{evidence_id}",
                        edge_type="chart_evidence",
                        status="derived",
                        label="图表引用",
                        score=80,
                        metadata={"chart_id": chart_id, "evidence_id": evidence_id},
                    )
                )
            for point_index, point in enumerate(data_points, start=1):
                point_label = read_string(point.get("label")) or read_string(point.get("subject")) or f"数据点 {point_index}"
                point_type = "indicator"
                point_name = point_label
                indicator_node_id = self._entity_node_id(point_name, point_type)
                self._register_entity(
                    entity_name=point_name,
                    entity_type=point_type,
                    aliases=unique_strings([read_string(point.get("subject")), point_name]),
                    score=70,
                    provenance=[
                        {
                            "unit_type": "chart",
                            "unit_id": chart_id,
                            "relation_type": "chart_data_point",
                            "source_node_id": node_id,
                            "data_point_index": point_index,
                        }
                    ],
                    matched_text=point_label,
                )
                self.add_edge(
                    KnowledgeGraphEdge(
                        edge_id=f"chart_indicator:{chart_id}:{point_index}",
                        source_node_id=node_id,
                        target_node_id=indicator_node_id,
                        edge_type="chart_indicator",
                        status="derived",
                        label="数据点",
                        score=70,
                        metadata={"chart_id": chart_id, "point_index": point_index},
                    )
                )

    def _add_subject_concept_nodes(self) -> None:
        subjects: list[str] = []
        for section in self.draft.sections:
            subjects.extend(read_string(item) or "" for item in section.get("template_subjects", []))
        for evidence in self.evidence_by_id.values():
            subjects.append(evidence.subject)
        for chart in self.draft.chart_suggestions:
            subjects.extend(read_string(item) or "" for item in chart.get("subjects", []))
        for subject in unique_strings(subjects):
            if not subject:
                continue
            concept_node_id = self._entity_node_id(subject, "concept")
            self._register_entity(
                entity_name=subject,
                entity_type="concept",
                aliases=unique_strings([subject]),
                score=85,
                provenance=[{"unit_type": "subject", "unit_id": subject, "relation_type": "subject_concept"}],
                matched_text=subject,
            )
            # Add explicit concept link to sections and evidence when the subject appears in metadata.
            for section in self.base_map.nodes:
                if section.node_type != "section":
                    continue
                if subject in str(section.metadata.get("summary") or "") or subject in str(section.metadata.get("section_id") or ""):
                    self.add_edge(
                        KnowledgeGraphEdge(
                            edge_id=f"section_concept:{section.node_id}:{concept_node_id}",
                            source_node_id=section.node_id,
                            target_node_id=concept_node_id,
                            edge_type="section_concept",
                            status="derived",
                            label="主题",
                            score=70,
                            metadata={"subject": subject, "section_id": section.entity_id},
                        )
                    )

    def _add_graph_text_entities(self) -> None:
        units = list(self._collect_text_units())
        for unit in units:
            candidates = extract_entity_candidates(unit.text)
            if not candidates:
                continue
            selected = candidates[:MAX_ENTITY_PER_UNIT]
            unit_entity_ids: list[str] = []
            for candidate in selected:
                relation_type = relation_type_for_unit(unit.unit_type)
                entity_node_id = self._register_entity(
                    entity_name=candidate.name,
                    entity_type=candidate.entity_type,
                    aliases=candidate.aliases,
                    score=candidate.score,
                    provenance=[
                        {
                            "unit_type": unit.unit_type,
                            "unit_id": unit.unit_id,
                            "relation_type": relation_type,
                            "source_node_id": unit.owner_node_id,
                            "matched_text": candidate.matched_text,
                        }
                    ],
                    matched_text=candidate.matched_text,
                )
                unit_entity_ids.append(entity_node_id)
                self.add_edge(
                    KnowledgeGraphEdge(
                        edge_id=f"{relation_type}:{unit.owner_node_id}:{entity_node_id}",
                        source_node_id=unit.owner_node_id,
                        target_node_id=entity_node_id,
                        edge_type=relation_type,
                        status="derived",
                        label=unit_label_for_type(unit.unit_type),
                        score=candidate.score,
                        metadata={
                            "unit_type": unit.unit_type,
                            "unit_id": unit.unit_id,
                            "matched_text": candidate.matched_text,
                            "entity_type": candidate.entity_type,
                        },
                    )
                )
                if unit.unit_type == "claim":
                    self._mark_node_mention(unit.owner_node_id, entity_node_id, "claim")
                elif unit.unit_type == "evidence":
                    self._mark_node_mention(unit.owner_node_id, entity_node_id, "evidence")
                elif unit.unit_type == "source":
                    self._mark_node_mention(unit.owner_node_id, entity_node_id, "source")
                elif unit.unit_type == "chart":
                    self._mark_node_mention(unit.owner_node_id, entity_node_id, "chart")
            self.unit_entities[unit.unit_id] = unit_entity_ids

    def _add_entity_cooccurrence_edges(self) -> None:
        for unit_id, entity_ids in self.unit_entities.items():
            unique_entity_ids = [entity_id for entity_id in unique_strings(entity_ids) if entity_id in self.nodes]
            for left, right in combinations(unique_entity_ids[:MAX_CO_OCCURRENCE_PER_UNIT], 2):
                edge_id = f"entity_related:{unit_id}:{left}:{right}"
                if edge_id in self.edges:
                    continue
                self.add_edge(
                    KnowledgeGraphEdge(
                        edge_id=edge_id,
                        source_node_id=left,
                        target_node_id=right,
                        edge_type="entity_related",
                        status="derived",
                        label="共现",
                        score=60,
                        metadata={"unit_id": unit_id, "relation_type": "co_occurrence"},
                    )
                )

    def _collect_text_units(self) -> list[GraphTextUnit]:
        units: list[GraphTextUnit] = []
        units.append(
            GraphTextUnit(
                unit_id=f"task:{self.task.task_id}",
                unit_type="task",
                owner_node_id=f"task:{self.task.task_id}",
                text=" ".join(
                    [
                        self.task.industry_name,
                        self.task.region,
                        self.task.time_range,
                        self.task.research_goal,
                        self.task.target_audience,
                        self.task.exclusion_scope,
                    ]
                ),
            )
        )
        units.append(
            GraphTextUnit(
                unit_id=f"draft:{self.draft.draft_id}",
                unit_type="draft",
                owner_node_id=f"draft:{self.draft.draft_id}",
                text=" ".join([self.draft.title, self.draft.markdown[:2000]]),
            )
        )
        for section in self.draft.sections:
            section_id = str(section.get("section_id") or "section")
            section_node_id = f"section:{section_id}"
            text_bits = [read_string(section.get("title")), read_string(section.get("summary")), read_string(section.get("missing_evidence_note"))]
            text_bits.extend(read_string(item) or "" for item in section.get("template_subjects", []))
            units.append(
                GraphTextUnit(
                    unit_id=f"section:{section_id}",
                    unit_type="section",
                    owner_node_id=section_node_id,
                    text=" ".join(bit for bit in text_bits if bit),
                    metadata={"section_id": section_id},
                )
            )
            for claim in section.get("claims", []):
                claim_id = str(claim.get("claim_id") or "claim")
                claim_node_id = f"claim:{claim_id}"
                units.append(
                    GraphTextUnit(
                        unit_id=f"claim:{claim_id}",
                        unit_type="claim",
                        owner_node_id=claim_node_id,
                        text=" ".join(
                            [
                                read_string(claim.get("claim_text")) or "",
                                read_string(claim.get("claim_type")) or "",
                                read_string(claim.get("status")) or "",
                            ]
                        ),
                        evidence_ids=tuple(str(evidence_id) for evidence_id in claim.get("evidence_ids", [])),
                        claim_id=claim_id,
                        metadata={"section_id": section_id},
                    )
                )
        for evidence in self.evidence_by_id.values():
            units.append(
                GraphTextUnit(
                    unit_id=f"evidence:{evidence.evidence_id}",
                    unit_type="evidence",
                    owner_node_id=f"evidence:{evidence.evidence_id}",
                    text=" ".join(
                        [
                            evidence.subject,
                            evidence.evidence_text,
                            evidence.quote,
                            evidence.metric_name or "",
                            evidence.value_text or "",
                            evidence.source_location or "",
                            evidence.region or "",
                            evidence.time_range or "",
                        ]
                    ),
                    evidence_ids=(str(evidence.evidence_id),),
                    source_ids=(str(evidence.source_id),),
                    metadata={"subject": evidence.subject},
                )
            )
        for source in self.source_by_id.values():
            preview = read_string(source.source_metadata.get("text_preview")) if isinstance(source.source_metadata, dict) else None
            units.append(
                GraphTextUnit(
                    unit_id=f"source:{source.source_id}",
                    unit_type="source",
                    owner_node_id=f"source:{source.source_id}",
                    text=" ".join(
                        [
                            source.source_name,
                            source.publisher or "",
                            source.description or "",
                            preview or "",
                        ]
                    ),
                    source_ids=(str(source.source_id),),
                    metadata={"publisher": source.publisher},
                )
            )
        for chart in self.draft.chart_suggestions:
            chart_id = str(chart.get("chart_id") or "chart")
            text_bits = [read_string(chart.get("title")) or "", read_string(chart.get("description")) or ""]
            interpretation = chart.get("interpretation") or {}
            if isinstance(interpretation, dict):
                text_bits.append(read_string(interpretation.get("summary")) or "")
                text_bits.extend(read_string(item) or "" for item in interpretation.get("key_observations", []))
            for point in chart.get("data_points", []):
                if isinstance(point, dict):
                    text_bits.extend(
                        [
                            read_string(point.get("label")) or "",
                            read_string(point.get("subject")) or "",
                            read_string(point.get("source_name")) or "",
                            read_string(point.get("source_location")) or "",
                        ]
                    )
            units.append(
                GraphTextUnit(
                    unit_id=f"chart:{chart_id}",
                    unit_type="chart",
                    owner_node_id=f"chart:{chart_id}",
                    text=" ".join(bit for bit in text_bits if bit),
                    chart_id=chart_id,
                    metadata={"chart_id": chart_id},
                )
            )
        return units

    def _register_entity(
        self,
        *,
        entity_name: str,
        entity_type: str,
        aliases: list[str] | tuple[str, ...],
        score: int,
        provenance: list[dict],
        matched_text: str,
    ) -> str:
        normalized_name = normalize_name(entity_name)
        if not normalized_name:
            normalized_name = normalize_name(matched_text)
        if not normalized_name:
            return self._entity_node_id(entity_name or matched_text or entity_type, entity_type)
        entity_type = normalize_entity_type(entity_type, entity_name, matched_text)
        node_id = self._entity_node_id(normalized_name, entity_type)
        label = entity_type_label(entity_type)
        title = normalized_name
        subtitle = f"{len(unique_strings(list(aliases) + [normalized_name]))} 个别名" if aliases else "抽取实体"
        existing = self.nodes.get(node_id)
        if existing is None:
            self.add_node(
                KnowledgeGraphNode(
                    node_id=node_id,
                    node_type=entity_type,
                    entity_id=normalized_name,
                    label=label,
                    title=title,
                    subtitle=subtitle,
                    status="derived",
                    score=score,
                    group="entity",
                    aliases=unique_strings(list(aliases) + [normalized_name]),
                    provenance=list(provenance),
                    metadata={
                        "entity_type": entity_type,
                        "normalized_name": normalized_name,
                        "aliases": unique_strings(list(aliases) + [normalized_name]),
                        "matched_text": matched_text,
                        "occurrence_count": 1,
                    },
                )
            )
        else:
            merged_aliases = unique_strings(existing["aliases"] + list(aliases) + [normalized_name])
            merged_provenance = merge_provenance(existing["provenance"], provenance)
            merged_metadata = {
                **existing["metadata"],
                "aliases": merged_aliases,
                "matched_text": matched_text or existing["metadata"].get("matched_text"),
                "occurrence_count": int(existing["metadata"].get("occurrence_count") or 0) + 1,
            }
            self.nodes[node_id] = {
                **existing,
                "score": max(int(existing.get("score") or 0), score),
                "aliases": merged_aliases,
                "provenance": merged_provenance,
                "metadata": merged_metadata,
            }
        self.entity_provenance[node_id].extend(provenance)
        self.entity_labels[node_id] = normalized_name
        self.entity_types[node_id] = entity_type
        return node_id

    def _mark_node_mention(self, owner_node_id: str, entity_node_id: str, unit_kind: str) -> None:
        node = self.nodes.get(entity_node_id)
        if node is None:
            return
        provenance = list(node["provenance"])
        provenance.append({"unit_type": unit_kind, "unit_id": owner_node_id, "relation_type": f"{unit_kind}_mention"})
        node["provenance"] = merge_provenance([], provenance)

    def _entity_node_id(self, name: str, entity_type: str) -> str:
        digest = hashlib.sha1(f"{entity_type}:{normalize_name(name)}".encode("utf-8")).hexdigest()[:12]
        return f"{entity_type}:{digest}"

    def _finalize_nodes_and_edges(self) -> tuple[list[KnowledgeGraphNode], list[KnowledgeGraphEdge]]:
        nodes = [
            KnowledgeGraphNode(
                node_id=node_id,
                node_type=node["node_type"],
                entity_id=node["entity_id"],
                label=node["label"],
                title=node["title"],
                subtitle=node["subtitle"],
                status=node["status"],
                score=read_optional_int(node.get("score")),
                group=node["group"],
                aliases=unique_strings(node.get("aliases", [])),
                provenance=merge_provenance([], node.get("provenance", [])),
                metadata=node.get("metadata", {}),
            )
            for node_id, node in self.nodes.items()
        ]
        edges = [
            KnowledgeGraphEdge(
                edge_id=edge_id,
                source_node_id=edge["source_node_id"],
                target_node_id=edge["target_node_id"],
                edge_type=edge["edge_type"],
                status=edge["status"],
                label=edge["label"],
                score=read_optional_int(edge.get("score")),
                metadata=edge.get("metadata", {}),
            )
            for edge_id, edge in self.edges.items()
        ]
        return nodes, edges

    @property
    def node_ids(self) -> set[str]:
        return set(self.nodes.keys())

    def add_node(self, node: KnowledgeGraphNode) -> None:
        existing = self.nodes.get(node.node_id)
        if existing is None:
            self.nodes[node.node_id] = node_to_dict(node)
            return
        merged_aliases = unique_strings(existing["aliases"] + node.aliases)
        merged_provenance = merge_provenance(existing["provenance"], node.provenance)
        merged_metadata = {**existing["metadata"], **node.metadata}
        new_score = max(read_optional_int(existing.get("score")) or 0, read_optional_int(node.score) or 0) or None
        status = choose_status(existing["status"], node.status)
        self.nodes[node.node_id] = {
            **existing,
            "label": existing["label"] or node.label,
            "title": node.title or existing["title"],
            "subtitle": node.subtitle or existing["subtitle"],
            "status": status,
            "score": new_score,
            "group": node.group or existing["group"],
            "aliases": merged_aliases,
            "provenance": merged_provenance,
            "metadata": merged_metadata,
        }

    def add_edge(self, edge: KnowledgeGraphEdge) -> None:
        if edge.edge_id in self.edges:
            return
        self.edges[edge.edge_id] = edge_to_dict(edge)


def convert_base_node(node: EvidenceMapNode) -> KnowledgeGraphNode:
    return KnowledgeGraphNode(
        node_id=node.node_id,
        node_type=node.node_type,
        entity_id=node.entity_id,
        label=node.label,
        title=node.title,
        subtitle=node.subtitle,
        status=node.status,
        score=node.score,
        group=node.group,
        aliases=[],
        provenance=[],
        metadata=node.metadata,
    )


def convert_base_edge(edge: EvidenceMapEdge) -> KnowledgeGraphEdge:
    return KnowledgeGraphEdge(
        edge_id=edge.edge_id,
        source_node_id=edge.source_node_id,
        target_node_id=edge.target_node_id,
        edge_type=edge.edge_type,
        status=edge.status,
        label=edge.label,
        score=edge.score,
        metadata=edge.metadata,
    )


def node_to_dict(node: KnowledgeGraphNode) -> dict:
    return {
        "node_id": node.node_id,
        "node_type": node.node_type,
        "entity_id": node.entity_id,
        "label": node.label,
        "title": node.title,
        "subtitle": node.subtitle,
        "status": node.status,
        "score": node.score,
        "group": node.group,
        "aliases": list(node.aliases),
        "provenance": list(node.provenance),
        "metadata": dict(node.metadata),
    }


def edge_to_dict(edge: KnowledgeGraphEdge) -> dict:
    return {
        "edge_id": edge.edge_id,
        "source_node_id": edge.source_node_id,
        "target_node_id": edge.target_node_id,
        "edge_type": edge.edge_type,
        "status": edge.status,
        "label": edge.label,
        "score": edge.score,
        "metadata": dict(edge.metadata),
    }


def triple_to_dict(triple: KnowledgeGraphTriple) -> dict:
    return {
        "triple_id": triple.triple_id,
        "subject_node_id": triple.subject_node_id,
        "subject_label": triple.subject_label,
        "subject_type": triple.subject_type,
        "predicate": triple.predicate,
        "predicate_label": triple.predicate_label,
        "object_node_id": triple.object_node_id,
        "object_label": triple.object_label,
        "object_type": triple.object_type,
        "status": triple.status,
        "score": triple.score,
        "evidence_ids": list(triple.evidence_ids),
        "source_ids": list(triple.source_ids),
        "provenance": [dict(item) for item in triple.provenance],
        "metadata": dict(triple.metadata),
    }


def build_triples(nodes: list[KnowledgeGraphNode], edges: list[KnowledgeGraphEdge]) -> list[KnowledgeGraphTriple]:
    node_by_id = {node.node_id: node for node in nodes}
    triples: list[KnowledgeGraphTriple] = []
    for edge in edges:
        subject = node_by_id.get(edge.source_node_id)
        object_node = node_by_id.get(edge.target_node_id)
        if subject is None or object_node is None:
            continue
        triples.append(
            KnowledgeGraphTriple(
                triple_id=edge.edge_id,
                subject_node_id=subject.node_id,
                subject_label=subject.title or subject.label or subject.node_id,
                subject_type=subject.node_type,
                predicate=edge.edge_type,
                predicate_label=edge.label or edge.edge_type,
                object_node_id=object_node.node_id,
                object_label=object_node.title or object_node.label or object_node.node_id,
                object_type=object_node.node_type,
                status=edge.status,
                score=edge.score,
                evidence_ids=collect_relation_ids(edge, subject, object_node, "evidence"),
                source_ids=collect_relation_ids(edge, subject, object_node, "source"),
                provenance=build_triple_provenance(edge, subject, object_node),
                metadata={
                    "edge_id": edge.edge_id,
                    "edge_type": edge.edge_type,
                    "source_node_id": edge.source_node_id,
                    "target_node_id": edge.target_node_id,
                    "subject_entity_id": subject.entity_id,
                    "object_entity_id": object_node.entity_id,
                    **dict(edge.metadata),
                },
            )
        )
    return triples


def collect_relation_ids(edge: KnowledgeGraphEdge, subject: KnowledgeGraphNode, object_node: KnowledgeGraphNode, id_kind: str) -> list[str]:
    singular_key = f"{id_kind}_id"
    plural_key = f"{id_kind}_ids"
    ids: list[str] = []
    for payload in (edge.metadata, subject.metadata, object_node.metadata):
        ids.extend(collect_explicit_ids(payload, singular_key, plural_key))
    if subject.node_type == id_kind and subject.entity_id:
        ids.append(subject.entity_id)
    if object_node.node_type == id_kind and object_node.entity_id:
        ids.append(object_node.entity_id)
    return unique_strings(ids)


def collect_explicit_ids(payload: dict | None, singular_key: str, plural_key: str) -> list[str]:
    if not isinstance(payload, dict):
        return []
    values: list[str] = []
    for key, value in payload.items():
        if key == singular_key:
            values.extend(read_id_values(value))
        elif key == plural_key:
            values.extend(read_id_values(value))
    return values


def read_id_values(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        values: list[str] = []
        for item in value:
            values.extend(read_id_values(item))
        return values
    text = str(value).strip()
    return [text] if text else []


def build_triple_provenance(edge: KnowledgeGraphEdge, subject: KnowledgeGraphNode, object_node: KnowledgeGraphNode) -> list[dict]:
    provenance = [
        {
            "unit_type": "relation",
            "unit_id": edge.edge_id,
            "relation_type": edge.edge_type,
            "source_node_id": edge.source_node_id,
            "target_node_id": edge.target_node_id,
        }
    ]
    provenance.extend({**item, "node_role": "subject"} for item in subject.provenance)
    provenance.extend({**item, "node_role": "object"} for item in object_node.provenance)
    return merge_provenance([], provenance)


def summarize_graph(nodes: list[KnowledgeGraphNode], edges: list[KnowledgeGraphEdge], triples: list[KnowledgeGraphTriple]) -> dict:
    node_type_counts = Counter(node.node_type for node in nodes)
    relation_type_counts = Counter(edge.edge_type for edge in edges)
    support_edges = [edge for edge in edges if edge.edge_type in {"claim_evidence", "claim_gap"}]
    direct_support_count = count_edges(support_edges, "direct_support")
    weak_support_count = count_edges(support_edges, "weak_support")
    missing_evidence_count = count_edges(support_edges, "missing_evidence")
    source_unavailable_count = count_edges(support_edges, "source_unavailable")
    untraced_edge_count = count_edges(support_edges, "untraced")
    claim_nodes = [node for node in nodes if node.node_type == "claim"]
    cited_claim_ids = {edge.source_node_id for edge in support_edges if edge.status not in {"missing_evidence", "untraced"}}
    direct_claim_ids = {edge.source_node_id for edge in support_edges if edge.status == "direct_support"}

    return {
        "section_count": count_nodes(nodes, "section"),
        "claim_count": count_nodes(nodes, "claim"),
        "evidence_count": count_nodes(nodes, "evidence"),
        "source_count": count_nodes(nodes, "source"),
        "gap_count": count_nodes(nodes, "gap"),
        "context_count": sum(count_nodes(nodes, node_type) for node_type in CONTEXT_NODE_TYPES),
        "chart_count": count_nodes(nodes, "chart"),
        "entity_count": sum(count_nodes(nodes, node_type) for node_type in ENTITY_NODE_TYPES),
        "concept_count": count_nodes(nodes, "concept"),
        "indicator_count": count_nodes(nodes, "indicator"),
        "company_count": count_nodes(nodes, "company"),
        "policy_count": count_nodes(nodes, "policy"),
        "product_count": count_nodes(nodes, "product"),
        "event_count": count_nodes(nodes, "event"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "triple_count": len(triples),
        "relation_count": len(edges),
        "direct_support_count": direct_support_count,
        "weak_support_count": weak_support_count,
        "missing_evidence_count": missing_evidence_count,
        "source_unavailable_count": source_unavailable_count,
        "untraced_edge_count": untraced_edge_count,
        "citation_coverage_percent": round((len(cited_claim_ids) / len(claim_nodes)) * 100) if claim_nodes else 0,
        "direct_support_percent": round((len(direct_claim_ids) / len(claim_nodes)) * 100) if claim_nodes else 0,
        "entity_mention_count": count_edges(edges, "claim_entity") + count_edges(edges, "evidence_entity") + count_edges(edges, "source_entity") + count_edges(edges, "chart_entity"),
        "chart_link_count": count_edges(edges, "chart_evidence") + count_edges(edges, "draft_chart") + count_edges(edges, "chart_indicator"),
        "node_type_counts": dict(node_type_counts),
        "relation_type_counts": dict(relation_type_counts),
    }


def count_nodes(nodes: list[KnowledgeGraphNode], node_type: str) -> int:
    return sum(1 for node in nodes if node.node_type == node_type)


def count_edges(edges: list[KnowledgeGraphEdge], status: str) -> int:
    return sum(1 for edge in edges if edge.status == status)


def knowledge_graph_snapshot(graph: KnowledgeGraphResult) -> dict:
    return {
        "task_id": str(graph.task_id),
        "draft_id": str(graph.draft_id),
        "draft_version": graph.draft_version,
        "report_template": graph.report_template,
        "template_name": graph.template_name,
        "graph_version": graph.graph_version,
        "graph_fingerprint": graph.graph_fingerprint,
        "generated_at": graph.generated_at.isoformat(),
        "enrichment_mode": graph.enrichment_mode,
        "warnings": list(graph.warnings),
        "snapshot_artifact_id": str(graph.snapshot_artifact_id) if graph.snapshot_artifact_id else None,
        "snapshot_path": graph.snapshot_path,
        "snapshot_svg_path": graph.snapshot_svg_path,
        "summary": graph.summary,
        "nodes": [node_to_dict(node) for node in graph.nodes],
        "edges": [edge_to_dict(edge) for edge in graph.edges],
        "triples": [triple_to_dict(triple) for triple in graph.triples],
    }


def stable_graph_fingerprint(graph: KnowledgeGraphResult) -> str:
    payload = {
        "task_id": str(graph.task_id),
        "draft_id": str(graph.draft_id),
        "draft_version": graph.draft_version,
        "report_template": graph.report_template,
        "template_name": graph.template_name,
        "graph_version": graph.graph_version,
        "enrichment_mode": graph.enrichment_mode,
        "warnings": list(graph.warnings),
        "summary": graph.summary,
        "nodes": [node_to_dict(node) for node in graph.nodes],
        "edges": [edge_to_dict(edge) for edge in graph.edges],
        "triples": [triple_to_dict(triple) for triple in graph.triples],
    }
    return hashlib.sha256(json_dump(payload).encode("utf-8")).hexdigest()


def build_knowledge_graph_svg(graph: KnowledgeGraphResult) -> str:
    lane_order = [
        ("context", 60, "上下文"),
        ("draft", 240, "草稿"),
        ("section", 420, "章节"),
        ("claim", 600, "结论"),
        ("chart", 780, "图表"),
        ("entity", 960, "实体"),
        ("evidence", 1140, "证据"),
        ("source_gap", 1320, "来源 / 缺口"),
    ]
    node_width = 170
    node_height = 58
    row_gap = 88
    nodes = position_graph_nodes(graph.nodes, lane_order, row_gap=row_gap)
    node_by_id = {node["node_id"]: node for node in nodes}
    height = max(420, max((node["y"] + node_height + 60 for node in nodes), default=420))
    width = 1510

    lane_markup = []
    for lane_key, x, label in lane_order:
        lane_markup.append(
            f'<text x="{x}" y="28" fill="#64748b" font-size="12" font-weight="700">{xml_text(label)}</text>'
            f'<line x1="{x - 14}" y1="40" x2="{x - 14}" y2="{height - 24}" stroke="#e2e8f0" stroke-width="1"/>'
        )

    edge_markup: list[str] = []
    for edge in graph.edges:
        source = node_by_id.get(edge.source_node_id)
        target = node_by_id.get(edge.target_node_id)
        if source is None or target is None:
            continue
        x1 = source["x"] + node_width
        y1 = source["y"] + node_height / 2
        x2 = target["x"]
        y2 = target["y"] + node_height / 2
        mid = max(32, (x2 - x1) / 2)
        edge_markup.append(
            f'<path d="M {x1} {y1} C {x1 + mid} {y1}, {x2 - mid} {y2}, {x2} {y2}" fill="none" stroke="{graph_edge_color(edge.status, edge.edge_type)}" stroke-width="2" opacity="0.8"/>'
        )

    node_markup: list[str] = []
    for node in nodes:
        node_markup.append(
            graph_node_markup(node, node_width=node_width, node_height=node_height)
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="知识图谱">
  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>
  {' '.join(lane_markup)}
  {' '.join(edge_markup)}
  {' '.join(node_markup)}
</svg>"""


def position_graph_nodes(nodes: list[KnowledgeGraphNode], lane_order: list[tuple[str, int, str]], *, row_gap: int) -> list[dict]:
    lane_x = {lane_key: x for lane_key, x, _ in lane_order}
    lane_counts: dict[str, int] = {}
    positioned: list[dict] = []
    sorted_nodes = sorted(nodes, key=lambda node: (lane_priority(node.node_type), node.group or "", -(node.score or 0), node.title))
    for node in sorted_nodes:
        lane_key = graph_lane_key(node.node_type)
        index = lane_counts.get(lane_key, 0)
        lane_counts[lane_key] = index + 1
        positioned.append(
            {
                **node_to_dict(node),
                "x": lane_x.get(lane_key, lane_x["entity"]),
                "y": 56 + index * row_gap,
            }
        )
    return positioned


def graph_node_markup(node: dict, *, node_width: int, node_height: int) -> str:
    fill = graph_node_fill(node["node_type"], node.get("status", ""))
    stroke = graph_node_stroke(node["status"])
    title = truncate(node["title"], 18)
    subtitle = truncate(node.get("subtitle") or node.get("label") or "", 24)
    node_id = xml_text(node["node_id"])
    label = xml_text(node["label"])
    title_text = xml_text(title)
    subtitle_text = xml_text(subtitle)
    x = node["x"]
    y = node["y"]
    return f"""
  <g>
    <rect x="{x}" y="{y}" width="{node_width}" height="{node_height}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>
    <text x="{x + 12}" y="{y + 22}" fill="#0f172a" font-size="12" font-weight="700">{title_text}</text>
    <text x="{x + 12}" y="{y + 42}" fill="#475569" font-size="11">{subtitle_text}</text>
    <text x="{x + node_width - 12}" y="{y + 18}" fill="#94a3b8" font-size="10" text-anchor="end">{label}</text>
    <title>{node_id}</title>
  </g>"""


def graph_lane_key(node_type: str) -> str:
    if node_type in {"task", "industry", "region", "time_range", "goal", "audience", "scope", "template"}:
        return "context"
    if node_type == "draft":
        return "draft"
    if node_type == "section":
        return "section"
    if node_type == "claim":
        return "claim"
    if node_type == "chart":
        return "chart"
    if node_type in ENTITY_NODE_TYPES:
        return "entity"
    if node_type == "evidence":
        return "evidence"
    return "source_gap"


def lane_priority(node_type: str) -> int:
    order = {"task": 0, "draft": 1, "section": 2, "claim": 3, "chart": 4, "entity": 5, "evidence": 6}
    return order.get(graph_lane_key(node_type), 7)


def graph_node_fill(node_type: str, status: str) -> str:
    palette = {
        "task": "#eff6ff",
        "draft": "#f8fafc",
        "industry": "#f0f9ff",
        "region": "#ecfeff",
        "time_range": "#f8fafc",
        "goal": "#f8fafc",
        "audience": "#f8fafc",
        "scope": "#f8fafc",
        "template": "#f8fafc",
        "section": "#f8fafc",
        "claim": "#ffffff",
        "chart": "#eff6ff",
        "entity": "#f8fafc",
        "company": "#ecfeff",
        "organization": "#ecfdf5",
        "policy": "#fffbeb",
        "product": "#f0f9ff",
        "indicator": "#eef2ff",
        "event": "#fff1f2",
        "concept": "#f8fafc",
        "evidence": "#eff6ff",
        "source": "#f0fdf4",
        "gap": "#fef3c7",
    }
    if status in {"missing_evidence", "source_unavailable", "weak_support"} and node_type in {"claim", "evidence", "gap"}:
        return "#fff7ed" if status == "weak_support" else "#fef2f2"
    return palette.get(node_type, "#ffffff")


def graph_node_stroke(status: str) -> str:
    return {
        "direct_support": "#10b981",
        "weak_support": "#f59e0b",
        "missing_evidence": "#ef4444",
        "source_unavailable": "#fb7185",
        "untraced": "#cbd5e1",
        "derived": "#cbd5e1",
        "active": "#cbd5e1",
        "ready": "#cbd5e1",
    }.get(status, "#cbd5e1")


def graph_edge_color(status: str, edge_type: str) -> str:
    if edge_type in {"task_context", "task_draft", "draft_chart", "chart_indicator", "section_concept", "entity_related"}:
        return {
            "derived": "#0ea5e9",
            "active": "#0ea5e9",
        }.get(status, "#38bdf8")
    return {
        "direct_support": "#10b981",
        "weak_support": "#f59e0b",
        "missing_evidence": "#ef4444",
        "source_unavailable": "#f43f5e",
        "untraced": "#94a3b8",
        "derived": "#38bdf8",
    }.get(status, "#94a3b8")


def relation_type_for_unit(unit_type: str) -> str:
    return {
        "claim": "claim_entity",
        "evidence": "evidence_entity",
        "source": "source_entity",
        "chart": "chart_entity",
        "section": "section_entity",
        "task": "task_entity",
        "draft": "draft_entity",
    }.get(unit_type, "entity_relation")


def unit_label_for_type(unit_type: str) -> str:
    return {
        "claim": "结论提及",
        "evidence": "证据提及",
        "source": "来源提及",
        "chart": "图表提及",
        "section": "章节提及",
        "task": "任务上下文",
        "draft": "草稿内容",
    }.get(unit_type, "实体提及")


def extract_entity_candidates(text: str) -> list[EntityCandidate]:
    normalized = normalize_text(text)
    if not normalized:
        return []

    candidates: dict[tuple[str, str], EntityCandidate] = {}
    for pattern in NAME_PATTERNS:
        for match in pattern.finditer(normalized):
            value = normalize_name(match.group(1) if match.groups() else match.group(0))
            if not value or value in STOPWORDS or len(value) < 2:
                continue
            entity_type = classify_entity_type(value, normalized)
            if entity_type == "concept" and value in STOPWORDS:
                continue
            if entity_type == "indicator" and not has_indicator_signal(value, normalized):
                continue
            confidence = candidate_confidence(value, entity_type, normalized)
            key = (entity_type, value)
            provenance = (
                {
                    "unit_type": "text",
                    "unit_id": value,
                    "relation_type": "text_extraction",
                    "matched_text": match.group(0),
                },
            )
            existing = candidates.get(key)
            if existing is None or confidence > existing.score:
                candidates[key] = EntityCandidate(
                    name=value,
                    entity_type=entity_type,
                    aliases=unique_strings([value, strip_suffix_alias(value)]),
                    score=confidence,
                    provenance=provenance,
                    matched_text=match.group(0),
                )
    ordered = sorted(candidates.values(), key=lambda item: (-item.score, len(item.name), item.name))
    return ordered


def classify_entity_type(name: str, text: str) -> str:
    if any(keyword in name for keyword in POLICY_KEYWORDS):
        return "policy"
    if any(suffix in name for suffix in ORG_SUFFIXES):
        return "company" if any(suffix in name for suffix in ("公司", "集团", "有限公司", "股份有限公司", "控股")) else "organization"
    if any(keyword in name for keyword in PRODUCT_KEYWORDS) or any(keyword in text for keyword in PRODUCT_KEYWORDS):
        return "product"
    if has_indicator_signal(name, text):
        return "indicator"
    if any(keyword in name for keyword in EVENT_KEYWORDS):
        return "event"
    if looks_like_region(name):
        return "region"
    return "concept"


def candidate_confidence(name: str, entity_type: str, text: str) -> int:
    confidence = 50 + min(30, text.count(name) * 8)
    if entity_type in {"company", "organization", "policy", "indicator", "region"}:
        confidence += 15
    if len(name) <= 4:
        confidence += 5
    return min(99, confidence)


def has_indicator_signal(name: str, text: str) -> bool:
    if any(char.isdigit() for char in name):
        return True
    if "%" in name or "％" in name or "同比" in text or "环比" in text or "CR" in name:
        return True
    if re.search(r"\d+(?:\.\d+)?", text):
        return True
    return False


def looks_like_region(name: str) -> bool:
    if name in {"中国", "全国", "全球"}:
        return True
    if name.endswith(("省", "市", "区", "县", "州", "国")):
        return True
    return False


def normalize_entity_type(entity_type: str, name: str, text: str) -> str:
    if entity_type in ENTITY_NODE_TYPES:
        return entity_type
    return classify_entity_type(name, text)


def entity_type_label(entity_type: str) -> str:
    return {
        "entity": "实体",
        "company": "公司",
        "organization": "组织",
        "policy": "政策",
        "product": "产品",
        "indicator": "指标",
        "event": "事件",
        "concept": "概念",
        "region": "地区",
    }.get(entity_type, "实体")


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalize_name(value: str) -> str:
    text = normalize_text(value)
    text = text.strip(" \t\r\n,，。；;:：()（）[]【】<>《》\"'“”")
    return text


def strip_suffix_alias(value: str) -> str:
    for suffix in ORG_SUFFIXES:
        if value.endswith(suffix) and len(value) > len(suffix):
            return value[: -len(suffix)]
    return value


def unique_strings(values: list[str] | tuple[str, ...]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = normalize_text(str(value))
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def merge_provenance(existing: list[dict], new_items: list[dict] | tuple[dict, ...]) -> list[dict]:
    merged: list[dict] = []
    seen: set[str] = set()
    for item in list(existing) + list(new_items):
        key = provenance_key(item)
        if key in seen:
            continue
        seen.add(key)
        merged.append(dict(item))
    return merged


def provenance_key(item: dict) -> str:
    return "|".join(
        [
            str(item.get("unit_type")),
            str(item.get("unit_id")),
            str(item.get("relation_type")),
            str(item.get("source_node_id")),
            str(item.get("matched_text")),
        ]
    )


def choose_status(existing: str, new: str) -> str:
    if existing in {"direct_support", "weak_support", "missing_evidence", "source_unavailable"}:
        return existing
    if new in {"direct_support", "weak_support", "missing_evidence", "source_unavailable"}:
        return new
    if existing and existing != "derived":
        return existing
    return new or existing or "derived"


def read_optional_string(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def read_optional_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return None


def read_string(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def truncate(value: str, length: int) -> str:
    return value if len(value) <= length else f"{value[:length]}..."


def json_dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, default=str)


def xml_text(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True
