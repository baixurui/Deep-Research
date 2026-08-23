from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ReportTemplateKey


@dataclass(frozen=True)
class ChartRecipe:
    chart_id: str
    chart_type: str
    title: str
    description: str
    subjects: tuple[str, ...] = ()
    numeric_only: bool = False
    min_points: int = 1
    limit: int = 8
    require_trend: bool = False


CHART_RECIPES: dict[str, ChartRecipe] = {
    "metric_table": ChartRecipe(
        chart_id="metric_table",
        chart_type="table",
        title="关键指标表",
        description="整理证据池中的指标、数值、单位、地区和时间口径。",
        numeric_only=True,
        min_points=1,
        limit=12,
    ),
    "trend_chart": ChartRecipe(
        chart_id="trend_chart",
        chart_type="line",
        title="趋势图草稿",
        description="根据多期或多指标数值生成趋势图草稿，后续需复核口径一致性。",
        numeric_only=True,
        min_points=2,
        limit=8,
        require_trend=True,
    ),
    "player_comparison": ChartRecipe(
        chart_id="player_comparison",
        chart_type="bar",
        title="玩家对比图草稿",
        description="对竞争份额、集中度或主要玩家信息进行对比展示。",
        subjects=("竞争格局",),
        min_points=1,
        limit=8,
    ),
    "industry_chain": ChartRecipe(
        chart_id="industry_chain",
        chart_type="network",
        title="产业链与约束关系图草稿",
        description="把基础设施、监管和需求侧证据组织为产业链关系草稿。",
        subjects=("基础设施", "政策监管", "用户需求"),
        min_points=1,
        limit=8,
    ),
    "competitor_scorecard": ChartRecipe(
        chart_id="competitor_scorecard",
        chart_type="table",
        title="竞品评分卡草稿",
        description="汇总竞争格局、用户需求和经营指标，形成玩家对比评分卡。",
        subjects=("竞争格局", "用户需求", "财务经营"),
        min_points=1,
        limit=12,
    ),
    "positioning_map": ChartRecipe(
        chart_id="positioning_map",
        chart_type="network",
        title="定位差异关系图草稿",
        description="把玩家、客群、能力和渠道证据组织为定位关系图。",
        subjects=("竞争格局", "用户需求", "基础设施", "综合事实"),
        min_points=1,
        limit=8,
    ),
    "policy_timeline": ChartRecipe(
        chart_id="policy_timeline",
        chart_type="table",
        title="政策事件与影响矩阵草稿",
        description="按政策监管证据整理政策动作、影响对象和后续观察点。",
        subjects=("政策监管",),
        min_points=1,
        limit=12,
    ),
    "policy_impact_network": ChartRecipe(
        chart_id="policy_impact_network",
        chart_type="network",
        title="政策影响路径图草稿",
        description="连接政策监管、市场规模、竞争格局和基础设施证据，展示影响路径。",
        subjects=("政策监管", "市场规模", "增长趋势", "竞争格局", "基础设施"),
        min_points=2,
        limit=10,
    ),
    "compliance_gap_table": ChartRecipe(
        chart_id="compliance_gap_table",
        chart_type="table",
        title="合规缺口清单草稿",
        description="整理政策约束、待补证缺口和潜在响应动作。",
        subjects=("政策监管", "综合事实"),
        min_points=1,
        limit=12,
    ),
}


def list_chart_recipes() -> list[ChartRecipe]:
    return list(CHART_RECIPES.values())


def chart_recipes_for_template(template_key: ReportTemplateKey | str | None) -> list[ChartRecipe]:
    from app.services.report_template_catalog import get_report_template

    template = get_report_template(template_key)
    return [recipe for recipe_id in template.chart_recipe_ids if (recipe := CHART_RECIPES.get(recipe_id)) is not None]
