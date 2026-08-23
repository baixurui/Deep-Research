from fastapi import APIRouter

from app.schemas.report_template import ReportTemplateRead
from app.services.report_template_catalog import list_report_templates

router = APIRouter()


@router.get("/report-templates", response_model=list[ReportTemplateRead])
def get_report_templates() -> list[ReportTemplateRead]:
    return [
        ReportTemplateRead.model_validate(
            {
                "key": template.key,
                "name": template.name,
                "description": template.description,
                "title_suffix": template.title_suffix,
                "version": template.version,
                "recommended_subjects": list(template.recommended_subjects),
                "sections": [
                    {
                        "section_id": section.section_id,
                        "title": section.title,
                        "subjects": list(section.subjects),
                        "min_evidence": section.min_evidence,
                    }
                    for section in template.sections
                ],
                "chart_recipe_ids": list(template.chart_recipe_ids),
            }
        )
        for template in list_report_templates()
    ]
