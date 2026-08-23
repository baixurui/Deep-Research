from app.models.enums import ReportTemplateKey
from app.schemas.common import SchemaBase


class ReportTemplateSectionRead(SchemaBase):
    section_id: str
    title: str
    subjects: list[str]
    min_evidence: int


class ReportTemplateRead(SchemaBase):
    key: ReportTemplateKey
    name: str
    description: str
    title_suffix: str
    version: str
    recommended_subjects: list[str]
    sections: list[ReportTemplateSectionRead]
    chart_recipe_ids: list[str]
