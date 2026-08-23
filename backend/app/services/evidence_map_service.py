from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.citation_trace import CitationTrace
from app.models.evidence import Evidence
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.source import Source


@dataclass(frozen=True)
class EvidenceMapNode:
    node_id: str
    node_type: str
    entity_id: str | None
    label: str
    title: str
    subtitle: str | None
    status: str
    score: int | None
    group: str | None
    metadata: dict


@dataclass(frozen=True)
class EvidenceMapEdge:
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str
    status: str
    label: str
    score: int | None
    metadata: dict


@dataclass(frozen=True)
class EvidenceMapResult:
    task_id: UUID
    draft_id: UUID
    draft_version: int
    report_template: str | None
    template_name: str | None
    nodes: list[EvidenceMapNode]
    edges: list[EvidenceMapEdge]
    summary: dict


class EvidenceMapError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class EvidenceMapService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_latest_map(self, task_id: UUID) -> EvidenceMapResult:
        self._get_task(task_id)
        draft = self._latest_draft(task_id)
        if draft is None:
            raise EvidenceMapError("暂无报告初稿，请先生成。", status_code=404)
        return self.get_map(task_id, draft.draft_id)

    def get_map(self, task_id: UUID, draft_id: UUID) -> EvidenceMapResult:
        task = self._get_task(task_id)
        draft = self._get_draft(task.task_id, draft_id)
        traces = self._load_traces(draft.draft_id)
        evidence_by_id = self._load_evidence(draft)
        source_by_id = self._load_sources(evidence_by_id.values(), traces)
        builder = EvidenceMapBuilder(draft=draft, traces=traces, evidence_by_id=evidence_by_id, source_by_id=source_by_id)
        nodes, edges = builder.build()
        return EvidenceMapResult(
            task_id=task.task_id,
            draft_id=draft.draft_id,
            draft_version=draft.version,
            report_template=read_optional_string(draft.draft_metadata.get("report_template")),
            template_name=read_optional_string(draft.draft_metadata.get("template_name")),
            nodes=nodes,
            edges=edges,
            summary=summarize_map(nodes, edges),
        )

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise EvidenceMapError("未找到研究任务。", status_code=404)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise EvidenceMapError("报告初稿不存在。", status_code=404)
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
        evidence_ids: set[str] = set(str(evidence_id) for evidence_id in draft.evidence_ids)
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


class EvidenceMapBuilder:
    def __init__(
        self,
        *,
        draft: ReportDraft,
        traces: list[CitationTrace],
        evidence_by_id: dict[str, Evidence],
        source_by_id: dict[str, Source],
    ) -> None:
        self.draft = draft
        self.traces = traces
        self.evidence_by_id = evidence_by_id
        self.source_by_id = source_by_id
        self.nodes: dict[str, EvidenceMapNode] = {}
        self.edges: dict[str, EvidenceMapEdge] = {}
        self.trace_by_claim_evidence = {
            (trace.claim_id, str(trace.evidence_id)): trace for trace in traces if trace.evidence_id is not None
        }
        self.gap_traces_by_claim: dict[str, list[CitationTrace]] = {}
        for trace in traces:
            if trace.evidence_id is None:
                self.gap_traces_by_claim.setdefault(trace.claim_id, []).append(trace)

    def build(self) -> tuple[list[EvidenceMapNode], list[EvidenceMapEdge]]:
        for section_index, section in enumerate(self.draft.sections, start=1):
            section_id = str(section.get("section_id", f"section-{section_index}"))
            self.add_section_node(section, section_index)
            claims = section.get("claims", [])
            for claim_index, claim in enumerate(claims, start=1):
                claim_id = str(claim.get("claim_id", f"{section_id}-C{claim_index}"))
                self.add_claim_node(section, claim, claim_index)
                self.add_edge(
                    EvidenceMapEdge(
                        edge_id=f"section_claim:{section_id}:{claim_id}",
                        source_node_id=f"section:{section_id}",
                        target_node_id=f"claim:{claim_id}",
                        edge_type="section_claim",
                        status=str(claim.get("status", "unknown")),
                        label="章节包含",
                        score=read_optional_int(claim.get("confidence")),
                        metadata={"section_id": section_id, "claim_id": claim_id},
                    )
                )
                self.add_claim_evidence_edges(section, claim)
        return list(self.nodes.values()), list(self.edges.values())

    def add_section_node(self, section: dict, section_index: int) -> None:
        section_id = str(section.get("section_id", f"section-{section_index}"))
        claims = section.get("claims", [])
        self.add_node(
            EvidenceMapNode(
                node_id=f"section:{section_id}",
                node_type="section",
                entity_id=section_id,
                label=f"S{section_index}",
                title=str(section.get("title") or section_id),
                subtitle=f"{len(claims)} 个 Claim",
                status=str(section.get("status", "unknown")),
                score=None,
                group=section_id,
                metadata={
                    "section_id": section_id,
                    "summary": section.get("summary"),
                    "missing_evidence_note": section.get("missing_evidence_note"),
                    "template_subjects": section.get("template_subjects", []),
                    "min_evidence": section.get("min_evidence"),
                },
            )
        )

    def add_claim_node(self, section: dict, claim: dict, claim_index: int) -> None:
        claim_id = str(claim.get("claim_id", f"claim-{claim_index}"))
        support_statuses = self.claim_support_statuses(claim)
        status = aggregate_claim_status(support_statuses, str(claim.get("status", "unknown")))
        self.add_node(
            EvidenceMapNode(
                node_id=f"claim:{claim_id}",
                node_type="claim",
                entity_id=claim_id,
                label=f"C{claim_index}",
                title=str(claim.get("claim_text") or claim_id),
                subtitle=str(claim.get("claim_type", "claim")),
                status=status,
                score=read_optional_int(claim.get("confidence")),
                group=str(section.get("section_id", "")),
                metadata={
                    "claim_id": claim_id,
                    "claim_type": claim.get("claim_type"),
                    "claim_status": claim.get("status"),
                    "evidence_ids": [str(evidence_id) for evidence_id in claim.get("evidence_ids", [])],
                },
            )
        )

    def add_claim_evidence_edges(self, section: dict, claim: dict) -> None:
        claim_id = str(claim.get("claim_id", "claim"))
        evidence_ids = [str(evidence_id) for evidence_id in claim.get("evidence_ids", [])]
        if not evidence_ids:
            self.add_gap_node_and_edge(section, claim, self.gap_traces_by_claim.get(claim_id, []), "missing_evidence")
            return

        for evidence_id in evidence_ids:
            trace = self.trace_by_claim_evidence.get((claim_id, evidence_id))
            evidence = self.evidence_by_id.get(evidence_id)
            if evidence is None:
                self.add_gap_node_and_edge(section, claim, [trace] if trace else [], "source_unavailable", missing_evidence_id=evidence_id)
                continue
            self.add_evidence_node(evidence, trace)
            self.add_edge(
                EvidenceMapEdge(
                    edge_id=f"claim_evidence:{claim_id}:{evidence_id}",
                    source_node_id=f"claim:{claim_id}",
                    target_node_id=f"evidence:{evidence_id}",
                    edge_type="claim_evidence",
                    status=trace.support_status.value if trace else "untraced",
                    label=citation_label(trace) if trace else "未溯源",
                    score=trace.support_score if trace else None,
                    metadata={
                        "claim_id": claim_id,
                        "evidence_id": evidence_id,
                        "support_reason": trace.support_reason if trace else None,
                        "quote_excerpt": trace.quote_excerpt if trace else None,
                        "citation_id": str(trace.citation_id) if trace else None,
                        "citation_label": trace.citation_label if trace else None,
                    },
                )
            )
            self.add_evidence_source_edge(evidence, trace)

    def add_gap_node_and_edge(
        self,
        section: dict,
        claim: dict,
        traces: list[CitationTrace],
        status: str,
        *,
        missing_evidence_id: str | None = None,
    ) -> None:
        claim_id = str(claim.get("claim_id", "claim"))
        gap_id = f"gap:{claim_id}:{missing_evidence_id or status}"
        trace = traces[0] if traces else None
        self.add_node(
            EvidenceMapNode(
                node_id=gap_id,
                node_type="gap",
                entity_id=missing_evidence_id,
                label="Gap",
                title="待补证" if status == "missing_evidence" else "Evidence 不可用",
                subtitle=missing_evidence_id,
                status=trace.support_status.value if trace else status,
                score=trace.support_score if trace else 0,
                group=str(section.get("section_id", "")),
                metadata={
                    "claim_id": claim_id,
                    "missing_evidence_id": missing_evidence_id,
                    "support_reason": trace.support_reason if trace else "该 Claim 未绑定 Evidence。",
                },
            )
        )
        self.add_edge(
            EvidenceMapEdge(
                edge_id=f"claim_gap:{claim_id}:{missing_evidence_id or status}",
                source_node_id=f"claim:{claim_id}",
                target_node_id=gap_id,
                edge_type="claim_gap",
                status=trace.support_status.value if trace else status,
                label=citation_label(trace) if trace else "待补证",
                score=trace.support_score if trace else 0,
                metadata={
                    "claim_id": claim_id,
                    "missing_evidence_id": missing_evidence_id,
                    "support_reason": trace.support_reason if trace else "该 Claim 未绑定 Evidence。",
                    "citation_id": str(trace.citation_id) if trace else None,
                },
            )
        )

    def add_evidence_node(self, evidence: Evidence, trace: CitationTrace | None) -> None:
        evidence_id = str(evidence.evidence_id)
        self.add_node(
            EvidenceMapNode(
                node_id=f"evidence:{evidence_id}",
                node_type="evidence",
                entity_id=evidence_id,
                label=evidence.subject,
                title=evidence.evidence_text,
                subtitle=evidence.metric_name or evidence.value_text or evidence.source_location,
                status=trace.support_status.value if trace else evidence.status.value,
                score=trace.support_score if trace else evidence.confidence_score,
                group=evidence.subject,
                metadata={
                    "evidence_id": evidence_id,
                    "evidence_type": evidence.evidence_type.value,
                    "subject": evidence.subject,
                    "quote": evidence.quote,
                    "metric_name": evidence.metric_name,
                    "value_text": evidence.value_text,
                    "numeric_value": evidence.numeric_value,
                    "unit": evidence.unit,
                    "region": evidence.region,
                    "time_range": evidence.time_range,
                    "source_location": evidence.source_location,
                    "confidence_score": evidence.confidence_score,
                    "evidence_status": evidence.status.value,
                },
            )
        )

    def add_evidence_source_edge(self, evidence: Evidence, trace: CitationTrace | None) -> None:
        if evidence.source_id is None:
            return
        source = self.source_by_id.get(str(evidence.source_id))
        if source is None:
            return
        self.add_source_node(source, trace)
        self.add_edge(
            EvidenceMapEdge(
                edge_id=f"evidence_source:{evidence.evidence_id}:{source.source_id}",
                source_node_id=f"evidence:{evidence.evidence_id}",
                target_node_id=f"source:{source.source_id}",
                edge_type="evidence_source",
                status=source.status.value,
                label=source.tier.value,
                score=None,
                metadata={
                    "source_id": str(source.source_id),
                    "source_url": source.source_url,
                    "publisher": source.publisher,
                    "tier": source.tier.value,
                },
            )
        )

    def add_source_node(self, source: Source, trace: CitationTrace | None) -> None:
        self.add_node(
            EvidenceMapNode(
                node_id=f"source:{source.source_id}",
                node_type="source",
                entity_id=str(source.source_id),
                label=source.tier.value,
                title=source.source_name,
                subtitle=source.publisher or source.source_url,
                status=source.status.value,
                score=trace.support_score if trace and trace.source_id == source.source_id else None,
                group=source.tier.value,
                metadata={
                    "source_id": str(source.source_id),
                    "source_type": source.source_type.value,
                    "source_url": source.source_url,
                    "normalized_url": source.normalized_url,
                    "publisher": source.publisher,
                    "license_status": source.license_status.value,
                    "access_method": source.access_method.value,
                    "tier": source.tier.value,
                    "status": source.status.value,
                    "failure_reason": source.failure_reason,
                },
            )
        )

    def claim_support_statuses(self, claim: dict) -> list[str]:
        claim_id = str(claim.get("claim_id", "claim"))
        statuses = [trace.support_status.value for trace in self.gap_traces_by_claim.get(claim_id, [])]
        for evidence_id in [str(evidence_id) for evidence_id in claim.get("evidence_ids", [])]:
            trace = self.trace_by_claim_evidence.get((claim_id, evidence_id))
            if trace is not None:
                statuses.append(trace.support_status.value)
            elif evidence_id in self.evidence_by_id:
                statuses.append("untraced")
            else:
                statuses.append("source_unavailable")
        return statuses

    def add_node(self, node: EvidenceMapNode) -> None:
        if node.node_id not in self.nodes:
            self.nodes[node.node_id] = node

    def add_edge(self, edge: EvidenceMapEdge) -> None:
        if edge.edge_id not in self.edges:
            self.edges[edge.edge_id] = edge


def summarize_map(nodes: list[EvidenceMapNode], edges: list[EvidenceMapEdge]) -> dict:
    claim_edges = [edge for edge in edges if edge.edge_type in {"claim_evidence", "claim_gap"}]
    claim_node_ids = {node.node_id for node in nodes if node.node_type == "claim"}
    cited_claim_ids = {edge.source_node_id for edge in claim_edges if edge.status not in {"missing_evidence", "untraced"}}
    direct_claim_ids = {edge.source_node_id for edge in claim_edges if edge.status == "direct_support"}
    return {
        "section_count": count_nodes(nodes, "section"),
        "claim_count": count_nodes(nodes, "claim"),
        "evidence_count": count_nodes(nodes, "evidence"),
        "source_count": count_nodes(nodes, "source"),
        "gap_count": count_nodes(nodes, "gap"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "direct_support_count": count_edges(claim_edges, "direct_support"),
        "weak_support_count": count_edges(claim_edges, "weak_support"),
        "missing_evidence_count": count_edges(claim_edges, "missing_evidence"),
        "source_unavailable_count": count_edges(claim_edges, "source_unavailable"),
        "untraced_edge_count": count_edges(claim_edges, "untraced"),
        "citation_coverage_percent": round((len(cited_claim_ids) / len(claim_node_ids)) * 100) if claim_node_ids else 0,
        "direct_support_percent": round((len(direct_claim_ids) / len(claim_node_ids)) * 100) if claim_node_ids else 0,
    }


def aggregate_claim_status(statuses: list[str], fallback: str) -> str:
    priority = ["missing_evidence", "source_unavailable", "weak_support", "untraced", "direct_support"]
    for status in priority:
        if status in statuses:
            return status
    return fallback


def citation_label(trace: CitationTrace | None) -> str:
    return trace.citation_label if trace else "未溯源"


def count_nodes(nodes: list[EvidenceMapNode], node_type: str) -> int:
    return sum(1 for node in nodes if node.node_type == node_type)


def count_edges(edges: list[EvidenceMapEdge], status: str) -> int:
    return sum(1 for edge in edges if edge.status == status)


def read_optional_string(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def read_optional_int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True
