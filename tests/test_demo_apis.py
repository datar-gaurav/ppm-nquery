"""Tests for the demo APIs: schemas, computed fields, filters, summary, audit."""
from fastapi.testclient import TestClient

from demo_apis.main import app

client = TestClient(app)


def test_list_all_ideas():
    r = client.get("/api/ideas")
    assert r.status_code == 200
    ideas = r.json()
    assert len(ideas) == 8


def test_computed_fields():
    r = client.get("/api/ideas/IDEA-1001")
    assert r.status_code == 200
    idea = r.json()
    assert idea["total_quarterly_estimate"] == 1400000
    assert idea["budget_variance"] == -200000  # over budget


def test_over_budget_filter():
    r = client.get("/api/ideas", params={"over_budget": True})
    assert r.status_code == 200
    ids = {i["idea_id"] for i in r.json()}
    assert ids == {"IDEA-1001", "IDEA-1004"}
    assert all(i["budget_variance"] < 0 for i in r.json())


def test_red_health_filter():
    r = client.get("/api/ideas", params={"health": "Red"})
    ids = {i["idea_id"] for i in r.json()}
    assert ids == {"IDEA-1001", "IDEA-1004"}


def test_approved_finance_filter():
    r = client.get("/api/ideas", params={"status": "Approved", "business_unit": "Finance"})
    ids = {i["idea_id"] for i in r.json()}
    assert ids == {"IDEA-1003"}


def test_budget_range_filter():
    r = client.get("/api/ideas", params={"min_budget": 1000000, "max_budget": 2000000})
    ids = {i["idea_id"] for i in r.json()}
    assert ids == {"IDEA-1001", "IDEA-1006"}


def test_unknown_idea_404():
    r = client.get("/api/ideas/IDEA-9999")
    assert r.status_code == 404


def test_summary_by_health():
    r = client.get("/api/ideas/summary", params={"group_by": "health"})
    assert r.status_code == 200
    body = r.json()
    counts = {b["group"]: b["count"] for b in body["buckets"]}
    assert counts["Red"] == 2
    assert sum(counts.values()) == 8


def test_summary_bad_group_by():
    r = client.get("/api/ideas/summary", params={"group_by": "owner"})
    assert r.status_code == 400


def test_audit_newest_first():
    r = client.get("/api/ideas/IDEA-1001/audit")
    assert r.status_code == 200
    entries = r.json()
    assert len(entries) == 5
    dates = [e["changed_date"] for e in entries]
    assert dates == sorted(dates, reverse=True)


def test_audit_field_filter():
    r = client.get("/api/ideas/IDEA-1001/audit", params={"field": "annual_approved_budget"})
    entries = r.json()
    assert len(entries) == 2
    assert all(e["field"] == "annual_approved_budget" for e in entries)


def test_cross_idea_audit_by_user():
    r = client.get("/api/audit", params={"changed_by": "Governance Board"})
    assert r.status_code == 200
    assert all(e["changed_by"] == "Governance Board" for e in r.json())
