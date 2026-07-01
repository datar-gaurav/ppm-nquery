"""Tests for PlanviewAdapter: OData query building, field mapping, filtering.

No live Planview tenant required — httpx.MockTransport stands in for the
OData feed, seeded with a couple of rows shaped like a live sandbox response
(https://apacpartners.pvcloud.com WorkDimension, verified manually).
"""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import httpx

from orchestrator.adapters.planview import PlanviewAdapter

ROWS = [
    {
        "ID": 1,
        "structure_code": "10003",
        "description": "Bill Payment Service",
        "schedule_start": None,
        "schedule_finish": None,
        "Investment_Status": "Pending",
        "Manager_Assessment": "Green",
        "Work_Manager": "Alex Chen",
    },
    {
        "ID": 2,
        "structure_code": "10052",
        "description": "CC Application Portal",
        "schedule_start": None,
        "schedule_finish": None,
        "Investment_Status": "Approved",
        "Manager_Assessment": "Red",
        "Work_Manager": "Priya Nair",
    },
]


def _adapter(rows=ROWS, capture=None) -> PlanviewAdapter:
    def handler(request: httpx.Request) -> httpx.Response:
        if capture is not None:
            capture.append(request)
        params = parse_qs(urlparse(str(request.url)).query)
        filter_clause = params.get("$filter", [None])[0]
        matched = rows
        if filter_clause and "Investment_Status eq" in filter_clause:
            value = filter_clause.split("'")[1]
            matched = [r for r in matched if r["Investment_Status"] == value]
        if filter_clause and "structure_code eq" in filter_clause:
            value = filter_clause.split("'")[1]
            matched = [r for r in matched if r["structure_code"] == value]
        return httpx.Response(200, json={"value": matched})

    client = httpx.Client(
        base_url="https://example.pvcloud.com/odataservice/odataservice.svc",
        transport=httpx.MockTransport(handler),
    )
    return PlanviewAdapter(
        odata_base="https://example.pvcloud.com/odataservice/odataservice.svc",
        username="server\\user",
        password="pw",
        client=client,
    )


def test_list_ideas_maps_fields():
    adapter = _adapter()
    ideas = adapter.list_ideas()
    assert len(ideas) == 2
    idea = ideas[0]
    assert idea["idea_id"] == "10003"
    assert idea["name"] == "Bill Payment Service"
    assert idea["status"] == "Pending"
    assert idea["health"] == "Green"
    assert idea["owner"] == "Alex Chen"
    # No PLANVIEW_FIELD_BUDGET configured -> budget defaults to 0, not fabricated.
    assert idea["annual_approved_budget"] == 0.0
    assert idea["budget_variance"] == 0.0


def test_list_ideas_filters_by_status_via_odata():
    adapter = _adapter()
    ideas = adapter.list_ideas(status="Approved")
    assert [i["idea_id"] for i in ideas] == ["10052"]


def test_get_idea_uses_filter_not_key_addressing():
    # Live tenant testing showed WorkDimension(1) 404s; must use $filter.
    calls = []
    adapter = _adapter(capture=calls)
    idea = adapter.get_idea("10052")
    assert idea is not None
    assert idea["name"] == "CC Application Portal"
    assert "$filter=" in str(calls[0].url) or "%24filter=" in str(calls[0].url)
    assert "(1)" not in str(calls[0].url) and "(2)" not in str(calls[0].url)


def test_get_idea_missing_returns_none():
    adapter = _adapter()
    assert adapter.get_idea("does-not-exist") is None


def test_summarize_ideas_groups_client_side():
    adapter = _adapter()
    summary = adapter.summarize_ideas("health")
    groups = {b["group"]: b["count"] for b in summary["buckets"]}
    assert groups == {"Green": 1, "Red": 1}


def test_summarize_ideas_rejects_bad_group_by():
    adapter = _adapter()
    try:
        adapter.summarize_ideas("not_a_field")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_get_audit_history_without_configured_entity_raises():
    adapter = _adapter()
    try:
        adapter.get_audit_history("10003")
        assert False, "expected NotImplementedError"
    except NotImplementedError:
        pass


def test_get_audit_history_queries_configured_entity():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/AuditTrail" in str(request.url)
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "idea_id": "10003",
                        "field": "status",
                        "old_value": "Draft",
                        "new_value": "Pending",
                        "changed_by": "Alex Chen",
                        "changed_date": "2026-01-05T00:00:00",
                    }
                ]
            },
        )

    client = httpx.Client(
        base_url="https://example.pvcloud.com/odataservice/odataservice.svc",
        transport=httpx.MockTransport(handler),
    )
    adapter = PlanviewAdapter(
        odata_base="https://example.pvcloud.com/odataservice/odataservice.svc",
        username="server\\user",
        password="pw",
        audit_entity="AuditTrail",
        client=client,
    )
    entries = adapter.get_audit_history("10003")
    assert len(entries) == 1
    assert entries[0]["field"] == "status"
