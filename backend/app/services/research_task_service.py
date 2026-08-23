import logging
import shutil
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.agent_run import AgentRun
from app.models.citation_trace import CitationTrace
from app.models.enums import PlanStatus, QualityReviewStatus, SourceStatus, TaskStatus, WorkspaceInitStatus
from app.models.evidence import Evidence
from app.models.export_record import ExportRecord
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.review_record import ReviewRecord
from app.models.source import Source
from app.repositories.research_task_repository import ResearchTaskRepository
from app.services.source_ingestion_service import resolve_storage_root


logger = logging.getLogger(__name__)


class ResearchTaskService:
    def __init__(self, session: Session) -> None:
        self.repository = ResearchTaskRepository(session)

    def create_task(self, **task_data) -> ResearchTask:
        task = ResearchTask(**task_data, status=TaskStatus.PLANNING)
        workspace = SharedWorkspace(task=task, init_status=WorkspaceInitStatus.READY)
        return self.repository.create_with_workspace(task, workspace)

    def get_task(self, task_id: UUID) -> ResearchTask | None:
        return self.repository.get(task_id)

    def list_tasks(self) -> list[ResearchTask]:
        return self.repository.list()

    def delete_task(self, task_id: UUID) -> dict | None:
        task = self.repository.get(task_id)
        if task is None:
            return None

        deleted_task_id = str(task.task_id)
        self.repository.session.delete(task)
        self.repository.session.commit()
        removed_paths = self._purge_task_storage(task_id)
        if removed_paths:
            logger.info("Removed task storage for %s: %s", deleted_task_id, ", ".join(removed_paths))
        return {
            "task_id": deleted_task_id,
            "status": "deleted",
            "message": "research task permanently deleted",
        }

    def list_task_summaries(self) -> list[dict]:
        tasks = self.repository.list()
        task_ids = [task.task_id for task in tasks]
        counts = {
            "source_count": self._counts_by_task(Source, task_ids),
            "ready_source_count": self._counts_by_task(Source, task_ids, Source.status == SourceStatus.READY),
            "evidence_count": self._counts_by_task(Evidence, task_ids),
            "draft_count": self._counts_by_task(ReportDraft, task_ids),
            "citation_count": self._counts_by_task(CitationTrace, task_ids),
            "quality_review_count": self._counts_by_task(ReviewRecord, task_ids),
            "export_count": self._counts_by_task(ExportRecord, task_ids),
            "agent_run_count": self._counts_by_task(AgentRun, task_ids),
        }
        latest_plans = self._latest_by_task(ResearchPlan, task_ids, ResearchPlan.plan_id)
        latest_drafts = self._latest_by_task(ReportDraft, task_ids, ReportDraft.draft_id)
        latest_reviews = self._latest_by_task(ReviewRecord, task_ids, ReviewRecord.review_id)
        latest_exports = self._latest_by_task(ExportRecord, task_ids, ExportRecord.export_id)

        return [
            self._task_summary_payload(
                task,
                counts=counts,
                latest_plan=latest_plans.get(task.task_id),
                latest_draft=latest_drafts.get(task.task_id),
                latest_review=latest_reviews.get(task.task_id),
                latest_export=latest_exports.get(task.task_id),
            )
            for task in tasks
        ]

    def _purge_task_storage(self, task_id: UUID) -> list[str]:
        storage_root = resolve_storage_root()
        removed_paths: list[str] = []
        for relative_dir in ("sources", "reports", "charts", "exports", "knowledge-graphs"):
            task_dir = storage_root / relative_dir / str(task_id)
            if not task_dir.exists():
                continue
            try:
                shutil.rmtree(task_dir)
                removed_paths.append(str(task_dir))
            except OSError as error:
                logger.warning("Failed to remove task storage path %s: %s", task_dir, error)
        return removed_paths

    def _counts_by_task(self, model, task_ids: list[UUID], *conditions) -> dict[UUID, int]:
        if not task_ids:
            return {}
        statement = select(model.task_id, func.count()).where(model.task_id.in_(task_ids), *conditions).group_by(model.task_id)
        return {task_id: int(count) for task_id, count in self.repository.session.execute(statement).all()}

    def _latest_by_task(self, model, task_ids: list[UUID], id_column) -> dict[UUID, object]:
        if not task_ids:
            return {}
        statement = select(model).where(model.task_id.in_(task_ids)).order_by(model.task_id, desc(model.created_at), desc(id_column))
        latest: dict[UUID, object] = {}
        for item in self.repository.session.scalars(statement).all():
            latest.setdefault(item.task_id, item)
        return latest

    def _task_summary_payload(
        self,
        task: ResearchTask,
        *,
        counts: dict[str, dict[UUID, int]],
        latest_plan: ResearchPlan | None,
        latest_draft: ReportDraft | None,
        latest_review: ReviewRecord | None,
        latest_export: ExportRecord | None,
    ) -> dict:
        task_counts = {
            key: values.get(task.task_id, 0)
            for key, values in counts.items()
        }
        task_counts["chart_count"] = len(latest_draft.chart_suggestions) if latest_draft else 0
        workflow_summary = task_workflow_summary(
            task=task,
            latest_plan=latest_plan,
            latest_draft=latest_draft,
            latest_review=latest_review,
            latest_export=latest_export,
            counts=task_counts,
        )
        return {
            "task_id": task.task_id,
            "workspace_id": task.workspace.workspace_id if task.workspace else None,
            "industry_name": task.industry_name,
            "region": task.region,
            "time_range": task.time_range,
            "report_template": task.report_template,
            "status": task.status,
            "created_at": task.created_at,
            "updated_at": task.updated_at,
            "workflow_summary": workflow_summary,
        }


def task_workflow_summary(
    *,
    task: ResearchTask,
    latest_plan: ResearchPlan | None,
    latest_draft: ReportDraft | None,
    latest_review: ReviewRecord | None,
    latest_export: ExportRecord | None,
    counts: dict[str, int],
) -> dict:
    workspace = task.workspace
    latest = {
        "plan_id": latest_plan.plan_id if latest_plan else None,
        "plan_status": latest_plan.status if latest_plan else None,
        "draft_id": latest_draft.draft_id if latest_draft else None,
        "draft_version": latest_draft.version if latest_draft else None,
        "draft_status": latest_draft.status if latest_draft else None,
        "quality_review_id": latest_review.review_id if latest_review else None,
        "quality_review_status": latest_review.status if latest_review else None,
        "quality_score": latest_review.score if latest_review else None,
        "export_id": latest_export.export_id if latest_export else None,
        "export_format": latest_export.export_format if latest_export else None,
        "export_status": latest_export.status if latest_export else None,
    }
    stage, stage_label, progress_percent, next_step = resolve_workflow_stage(
        task=task,
        latest_plan=latest_plan,
        latest_draft=latest_draft,
        latest_review=latest_review,
        latest_export=latest_export,
        counts=counts,
    )
    return {
        "stage": stage,
        "stage_label": stage_label,
        "progress_percent": progress_percent,
        "workspace": {
            "init_status": workspace.init_status if workspace else None,
            "source_pool_status": workspace.source_pool_status if workspace else None,
            "evidence_pool_status": workspace.evidence_pool_status if workspace else None,
            "draft_pool_status": workspace.draft_pool_status if workspace else None,
            "chart_pool_status": workspace.chart_pool_status if workspace else None,
            "review_record_status": workspace.review_record_status if workspace else None,
        },
        "counts": counts,
        "latest": latest,
        "next_step": next_step,
    }


def resolve_workflow_stage(
    *,
    task: ResearchTask,
    latest_plan: ResearchPlan | None,
    latest_draft: ReportDraft | None,
    latest_review: ReviewRecord | None,
    latest_export: ExportRecord | None,
    counts: dict[str, int],
) -> tuple[str, str, int, dict]:
    if task.status == TaskStatus.CANCELLED:
        return (
            "cancelled",
            "任务已终止",
            0,
            next_step("task_closed", "查看任务详情", "任务已终止，可查看历史记录。", "task_detail", task.task_id, blocked=True),
        )

    workspace = task.workspace
    if workspace is None or workspace.init_status != WorkspaceInitStatus.READY:
        return (
            "workspace",
            "工作区待就绪",
            5,
            next_step("inspect_workspace", "检查共享工作区", "共享工作区尚未就绪，需先处理初始化状态。", "task_detail", task.task_id, blocked=True),
        )

    if latest_plan is None:
        return (
            "planning",
            "研究计划生成",
            15,
            next_step("inspect_plan", "查看任务详情", "任务已创建，等待研究计划生成结果。", "task_detail", task.task_id),
        )

    if latest_plan.status == PlanStatus.WAITING_CONFIRMATION:
        return (
            "plan_confirmation",
            "研究计划确认",
            25,
            next_step("confirm_plan", "确认研究计划", "确认后才能进入资料发现、接入和证据抽取。", "plan_confirmation", latest_plan.plan_id),
        )

    if latest_plan.status != PlanStatus.CONFIRMED:
        return (
            "plan_revision",
            "研究计划待处理",
            20,
            next_step("review_plan", "查看研究计划", "研究计划尚未确认，需要继续处理计划状态。", "plan_confirmation", latest_plan.plan_id),
        )

    if counts.get("ready_source_count", 0) == 0:
        return (
            "source_ingestion",
            "资料接入",
            35,
            next_step("ingest_sources", "接入资料", "导入公开来源或授权文件，形成可抽取的来源池。", "ingestion", task.task_id),
        )

    if counts.get("evidence_count", 0) == 0:
        return (
            "evidence_extraction",
            "证据抽取",
            50,
            next_step("extract_evidence", "抽取证据", "从可用来源抽取事实、指标和表格行。", "ingestion", task.task_id),
        )

    if latest_draft is None:
        return (
            "draft_generation",
            "报告初稿",
            65,
            next_step("generate_draft", "生成报告初稿", "基于证据池生成报告、图表资产和 Claim-Evidence 绑定。", "draft", task.task_id),
        )

    if latest_review is None:
        return (
            "quality_review",
            "质量门禁",
            78,
            next_step("run_quality_review", "运行质量门禁", "生成引用溯源并检查无证据、弱证据和来源可复查问题。", "draft", task.task_id),
        )

    if latest_review.status != QualityReviewStatus.PASSED:
        return (
            "human_review",
            "人审修订",
            84,
            next_step("apply_human_review", "处理人审修订", "根据质量门禁 findings 修订报告后重新复核。", "draft", task.task_id),
        )

    if latest_export is None:
        return (
            "export",
            "版本导出",
            92,
            next_step("create_export", "创建发布包", "质量门禁已通过，可生成 DOCX、PDF、PPTX 或 Markdown ZIP。", "draft", task.task_id),
        )

    return (
        "delivered",
        "交付包已生成",
        100,
        next_step("open_export", "查看交付包", "已生成可追溯版本包，可继续下载或重新导出。", "draft", task.task_id),
    )


def next_step(key: str, label: str, description: str, target: str, target_id: UUID | None, *, blocked: bool = False) -> dict:
    return {
        "key": key,
        "label": label,
        "description": description,
        "target": target,
        "target_id": target_id,
        "blocked": blocked,
    }
