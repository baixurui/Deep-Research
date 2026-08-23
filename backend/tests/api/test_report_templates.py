from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_report_templates_returns_v2_catalog():
    response = client.get("/api/v1/report-templates")

    assert response.status_code == 200
    body = response.json()
    keys = {template["key"] for template in body}
    assert {"industry_entry", "competitive_scan", "policy_impact"}.issubset(keys)

    policy_template = next(template for template in body if template["key"] == "policy_impact")
    assert policy_template["name"] == "政策影响分析"
    assert policy_template["version"] == "v2.01"
    assert "政策监管" in policy_template["recommended_subjects"]
    assert any(section["section_id"] == "policy_baseline" for section in policy_template["sections"])
    assert "policy_impact_network" in policy_template["chart_recipe_ids"]
    assert any(recipe["chart_id"] == "policy_impact_network" for recipe in policy_template["chart_recipes"])
    assert all("title" in recipe and "min_points" in recipe for recipe in policy_template["chart_recipes"])


def test_list_report_chart_recipes_can_filter_by_template():
    all_response = client.get("/api/v1/report-chart-recipes")
    policy_response = client.get("/api/v1/report-chart-recipes?report_template=policy_impact")

    assert all_response.status_code == 200
    assert policy_response.status_code == 200
    all_recipe_ids = {recipe["chart_id"] for recipe in all_response.json()}
    policy_recipe_ids = {recipe["chart_id"] for recipe in policy_response.json()}
    assert {"metric_table", "trend_chart", "competitor_scorecard", "policy_impact_network"}.issubset(all_recipe_ids)
    assert "policy_impact_network" in policy_recipe_ids
    assert "competitor_scorecard" not in policy_recipe_ids
