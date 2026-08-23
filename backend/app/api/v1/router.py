from fastapi import APIRouter

from app.api.v1.agent_runs import router as agent_runs_router
from app.api.v1.citation_traces import router as citation_traces_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.evidence_maps import router as evidence_maps_router
from app.api.v1.knowledge_graphs import router as knowledge_graphs_router
from app.api.v1.health import router as health_router
from app.api.v1.human_reviews import router as human_reviews_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.quality_reviews import router as quality_reviews_router
from app.api.v1.report_templates import router as report_templates_router
from app.api.v1.research_plans import router as research_plans_router
from app.api.v1.research_tasks import router as research_tasks_router
from app.api.v1.report_exports import router as report_exports_router
from app.api.v1.report_drafts import router as report_drafts_router
from app.api.v1.source_discovery import router as source_discovery_router
from app.api.v1.sources import router as sources_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(jobs_router)
api_router.include_router(report_templates_router)
api_router.include_router(research_tasks_router)
api_router.include_router(agent_runs_router)
api_router.include_router(research_plans_router)
api_router.include_router(sources_router)
api_router.include_router(source_discovery_router)
api_router.include_router(evidence_router)
api_router.include_router(evidence_maps_router)
api_router.include_router(knowledge_graphs_router)
api_router.include_router(report_drafts_router)
api_router.include_router(citation_traces_router)
api_router.include_router(quality_reviews_router)
api_router.include_router(human_reviews_router)
api_router.include_router(report_exports_router)
