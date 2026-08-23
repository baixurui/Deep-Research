from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ReportTemplateKey


@dataclass(frozen=True)
class ReportSectionTemplate:
    section_id: str
    title: str
    subjects: tuple[str, ...]
    min_evidence: int


@dataclass(frozen=True)
class ReportTemplateDefinition:
    key: ReportTemplateKey
    name: str
    description: str
    title_suffix: str
    version: str
    sections: tuple[ReportSectionTemplate, ...]
    chart_recipe_ids: tuple[str, ...]
    recommended_subjects: tuple[str, ...]


INDUSTRY_ENTRY_SECTIONS: tuple[ReportSectionTemplate, ...] = (
    ReportSectionTemplate(
        section_id="executive_summary",
        title="摘要与关键结论",
        subjects=("市场规模", "增长趋势", "竞争格局", "政策监管", "基础设施", "财务经营", "用户需求", "综合事实"),
        min_evidence=2,
    ),
    ReportSectionTemplate(section_id="scope_method", title="研究范围与方法", subjects=(), min_evidence=0),
    ReportSectionTemplate(section_id="market_growth", title="市场规模与增长趋势", subjects=("市场规模", "增长趋势"), min_evidence=1),
    ReportSectionTemplate(section_id="competition", title="竞争格局与主要玩家", subjects=("竞争格局",), min_evidence=1),
    ReportSectionTemplate(section_id="policy", title="政策监管与合规边界", subjects=("政策监管",), min_evidence=1),
    ReportSectionTemplate(section_id="value_chain", title="产业链与基础设施", subjects=("基础设施",), min_evidence=1),
    ReportSectionTemplate(section_id="demand_business", title="用户需求与商业模式", subjects=("用户需求", "财务经营"), min_evidence=1),
    ReportSectionTemplate(section_id="risks", title="风险与不确定性", subjects=("政策监管", "竞争格局", "财务经营", "综合事实"), min_evidence=1),
    ReportSectionTemplate(section_id="entry_opportunities", title="进入机会与后续补证清单", subjects=("市场规模", "增长趋势", "竞争格局", "用户需求", "基础设施"), min_evidence=2),
)


COMPETITIVE_SCAN_SECTIONS: tuple[ReportSectionTemplate, ...] = (
    ReportSectionTemplate(
        section_id="executive_summary",
        title="摘要与竞争结论",
        subjects=("市场规模", "增长趋势", "竞争格局", "财务经营", "用户需求", "综合事实"),
        min_evidence=2,
    ),
    ReportSectionTemplate(section_id="scope_method", title="研究范围与方法", subjects=(), min_evidence=0),
    ReportSectionTemplate(section_id="competitor_map", title="竞品格局与玩家分层", subjects=("竞争格局", "财务经营", "用户需求"), min_evidence=2),
    ReportSectionTemplate(section_id="market_positioning", title="市场定位与客群差异", subjects=("用户需求", "竞争格局", "综合事实"), min_evidence=1),
    ReportSectionTemplate(section_id="capability_comparison", title="产品能力与商业模式对比", subjects=("用户需求", "财务经营", "基础设施", "竞争格局"), min_evidence=1),
    ReportSectionTemplate(section_id="pricing_revenue", title="价格、收入与经营指标", subjects=("财务经营", "市场规模"), min_evidence=1),
    ReportSectionTemplate(section_id="channel_ecosystem", title="渠道与生态合作", subjects=("基础设施", "用户需求", "综合事实"), min_evidence=1),
    ReportSectionTemplate(section_id="risk_watchlist", title="竞争风险与监测清单", subjects=("竞争格局", "政策监管", "财务经营"), min_evidence=1),
    ReportSectionTemplate(section_id="actionable_moves", title="可行动机会与补证清单", subjects=("竞争格局", "用户需求", "财务经营", "综合事实"), min_evidence=2),
)


POLICY_IMPACT_SECTIONS: tuple[ReportSectionTemplate, ...] = (
    ReportSectionTemplate(
        section_id="executive_summary",
        title="摘要与政策影响结论",
        subjects=("政策监管", "市场规模", "增长趋势", "竞争格局", "基础设施", "综合事实"),
        min_evidence=2,
    ),
    ReportSectionTemplate(section_id="scope_method", title="研究范围与方法", subjects=(), min_evidence=0),
    ReportSectionTemplate(section_id="policy_baseline", title="政策基线与监管目标", subjects=("政策监管",), min_evidence=1),
    ReportSectionTemplate(section_id="compliance_requirements", title="合规要求与约束边界", subjects=("政策监管", "综合事实"), min_evidence=1),
    ReportSectionTemplate(section_id="market_impact", title="对市场规模与增长节奏的影响", subjects=("市场规模", "增长趋势", "政策监管"), min_evidence=1),
    ReportSectionTemplate(section_id="competition_impact", title="对竞争格局和准入门槛的影响", subjects=("竞争格局", "政策监管", "基础设施"), min_evidence=1),
    ReportSectionTemplate(section_id="value_chain_impact", title="对产业链与基础设施的影响", subjects=("基础设施", "政策监管"), min_evidence=1),
    ReportSectionTemplate(section_id="risk_scenarios", title="政策风险场景与触发信号", subjects=("政策监管", "综合事实"), min_evidence=1),
    ReportSectionTemplate(section_id="response_plan", title="响应策略与后续补证清单", subjects=("政策监管", "竞争格局", "市场规模", "增长趋势"), min_evidence=2),
)


REPORT_TEMPLATES: dict[ReportTemplateKey, ReportTemplateDefinition] = {
    ReportTemplateKey.INDUSTRY_ENTRY: ReportTemplateDefinition(
        key=ReportTemplateKey.INDUSTRY_ENTRY,
        name="行业进入研究",
        description="评估市场空间、竞争格局、政策约束、产业链基础和进入机会。",
        title_suffix="行业进入研究报告初稿",
        version="v2.01",
        sections=INDUSTRY_ENTRY_SECTIONS,
        chart_recipe_ids=("metric_table", "trend_chart", "player_comparison", "industry_chain"),
        recommended_subjects=("市场规模", "增长趋势", "竞争格局", "政策监管", "基础设施", "用户需求", "财务经营"),
    ),
    ReportTemplateKey.COMPETITIVE_SCAN: ReportTemplateDefinition(
        key=ReportTemplateKey.COMPETITIVE_SCAN,
        name="竞品扫描",
        description="围绕玩家分层、定位差异、能力对比、渠道生态和竞争风险形成可行动扫描。",
        title_suffix="竞品扫描报告初稿",
        version="v2.01",
        sections=COMPETITIVE_SCAN_SECTIONS,
        chart_recipe_ids=("competitor_scorecard", "player_comparison", "positioning_map", "metric_table", "trend_chart"),
        recommended_subjects=("竞争格局", "用户需求", "财务经营", "基础设施", "市场规模", "增长趋势"),
    ),
    ReportTemplateKey.POLICY_IMPACT: ReportTemplateDefinition(
        key=ReportTemplateKey.POLICY_IMPACT,
        name="政策影响分析",
        description="拆解政策基线、合规边界、市场节奏、竞争门槛、产业链影响和响应策略。",
        title_suffix="政策影响分析报告初稿",
        version="v2.01",
        sections=POLICY_IMPACT_SECTIONS,
        chart_recipe_ids=("policy_timeline", "policy_impact_network", "compliance_gap_table", "metric_table", "trend_chart"),
        recommended_subjects=("政策监管", "市场规模", "增长趋势", "竞争格局", "基础设施", "综合事实"),
    ),
}


def list_report_templates() -> list[ReportTemplateDefinition]:
    return list(REPORT_TEMPLATES.values())


def get_report_template(template_key: ReportTemplateKey | str | None) -> ReportTemplateDefinition:
    if template_key is None:
        return REPORT_TEMPLATES[ReportTemplateKey.INDUSTRY_ENTRY]
    try:
        key = ReportTemplateKey(template_key)
    except ValueError:
        key = ReportTemplateKey.INDUSTRY_ENTRY
    return REPORT_TEMPLATES[key]
