"""Tests for the deterministic render-block builder."""
from orchestrator.render import build_render


def test_list_ideas_renders_table():
    ideas = [
        {
            "idea_id": "IDEA-1001",
            "name": "Portal",
            "status": "Approved",
            "health": "Red",
            "annual_approved_budget": 1200000,
            "total_quarterly_estimate": 1400000,
            "budget_variance": -200000,
        }
    ]
    render = build_render([("list_ideas", {"over_budget": True}, ideas)])
    assert render["type"] == "table"
    assert render["rows"][0][0] == "IDEA-1001"


def test_numeric_audit_renders_line_chart():
    entries = [
        {
            "idea_id": "IDEA-1001",
            "field": "annual_approved_budget",
            "old_value": 1000000,
            "new_value": 1200000,
            "changed_date": "2026-05-10T10:00:00Z",
        },
        {
            "idea_id": "IDEA-1001",
            "field": "annual_approved_budget",
            "old_value": 900000,
            "new_value": 1000000,
            "changed_date": "2026-02-15T11:20:00Z",
        },
    ]
    render = build_render([("get_audit_history", {"field": "annual_approved_budget"}, entries)])
    assert render["type"] == "line_chart"
    # oldest-first, starts from the earliest old_value
    assert render["series"][0]["values"] == [900000, 1000000, 1200000]


def test_mixed_field_audit_renders_table():
    entries = [
        {"idea_id": "IDEA-1001", "field": "health", "old_value": "Amber", "new_value": "Red", "changed_date": "2026-06-20T10:12:00Z", "changed_by": "X", "comment": "c"},
        {"idea_id": "IDEA-1001", "field": "status", "old_value": "Submitted", "new_value": "Approved", "changed_date": "2026-02-01T09:00:00Z", "changed_by": "Y", "comment": "d"},
    ]
    render = build_render([("get_audit_history", {}, entries)])
    assert render["type"] == "table"


def test_summary_renders_bar_chart():
    summary = {
        "group_by": "health",
        "buckets": [
            {"group": "Green", "count": 3, "total_approved_budget": 6200000, "total_quarterly_estimate": 6000000},
            {"group": "Red", "count": 2, "total_approved_budget": 1800000, "total_quarterly_estimate": 2150000},
        ],
    }
    render = build_render([("summarize_ideas", {"group_by": "health"}, summary)])
    assert render["type"] == "bar_chart"
    assert render["labels"] == ["Green", "Red"]


def test_empty_executions_render_none():
    assert build_render([])["type"] == "none"
