from app.models.enums import ReportTemplateKey
from app.schemas.common import SchemaBase


class ReportTemplateSectionRead(SchemaBase):
    section_id: str
    title: str
    subjects: list[str]
    min_evidence: int


class ReportChartRecipeRead(SchemaBase):
    chart_id: str
    chart_type: str
    title: str
    description: str
    subjects: list[str]
    numeric_only: bool
    min_points: int
    limit: int
    require_trend: bool


class ReportTemplateRead(SchemaBase):
    key: ReportTemplateKey
    name: str
    description: str
    title_suffix: str
    version: str
    recommended_subjects: list[str]
    sections: list[ReportTemplateSectionRead]
    chart_recipe_ids: list[str]
    chart_recipes: list[ReportChartRecipeRead]
