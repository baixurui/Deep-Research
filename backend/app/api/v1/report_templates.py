from fastapi import APIRouter

from app.models.enums import ReportTemplateKey
from app.schemas.report_template import ReportChartRecipeRead, ReportTemplateRead
from app.services.chart_recipe_catalog import ChartRecipe, chart_recipes_for_template, list_chart_recipes
from app.services.report_template_catalog import list_report_templates

router = APIRouter()


@router.get("/report-chart-recipes", response_model=list[ReportChartRecipeRead])
def get_report_chart_recipes(report_template: ReportTemplateKey | None = None) -> list[ReportChartRecipeRead]:
    recipes = chart_recipes_for_template(report_template) if report_template else list_chart_recipes()
    return [serialize_chart_recipe(recipe) for recipe in recipes]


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
                "chart_recipes": [serialize_chart_recipe(recipe) for recipe in chart_recipes_for_template(template.key)],
            }
        )
        for template in list_report_templates()
    ]


def serialize_chart_recipe(recipe: ChartRecipe) -> ReportChartRecipeRead:
    return ReportChartRecipeRead.model_validate(
        {
            "chart_id": recipe.chart_id,
            "chart_type": recipe.chart_type,
            "title": recipe.title,
            "description": recipe.description,
            "subjects": list(recipe.subjects),
            "numeric_only": recipe.numeric_only,
            "min_points": recipe.min_points,
            "limit": recipe.limit,
            "require_trend": recipe.require_trend,
        }
    )
