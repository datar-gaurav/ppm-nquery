"""Acceptance integration tests for the §7.4 supported-question catalogue.

Each case drives the real orchestration pipeline (tool dispatch -> live demo
APIs in-process -> render) with a scripted LLM that emits the tool call(s) the
model is expected to choose for that question. Because the demo APIs return
correctly-filtered, grounded data only when the *parameters* are right, the
grounded assertions also validate the tool arguments — not just the tool name.

A separate live-LLM smoke test (skipped without an API key) checks that a real
model actually selects a sensible tool.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

from demo_apis.main import app as demo_app
from orchestrator.adapters.mock import MockAdapter
from orchestrator.chat import Orchestrator
from orchestrator.llm.base import LLMClient, LLMTurn, ToolCall


class ScriptedLLM(LLMClient):
    """Replays a fixed list of turns; the final turn carries the answer text."""

    def __init__(self, turns: List[LLMTurn]):
        self._turns = list(turns)
        self.seen_system: str | None = None

    @property
    def model(self) -> str:
        return "scripted"

    def run(self, system, messages, tools) -> LLMTurn:
        self.seen_system = system
        return self._turns.pop(0) if self._turns else LLMTurn(text="(done)")


@pytest.fixture
def adapter() -> MockAdapter:
    # TestClient is a sync httpx.Client wired to the demo ASGI app in-process.
    return MockAdapter("http://testserver", client=TestClient(demo_app))


def _tool(name: str, **args: Any) -> LLMTurn:
    return LLMTurn(tool_calls=[ToolCall(id="t", name=name, arguments=args)])


_FINAL = LLMTurn(text="Here is the answer.")


def _run(adapter: MockAdapter, turns: List[LLMTurn]) -> Dict[str, Any]:
    orch = Orchestrator(ScriptedLLM(turns), adapter)
    return orch.handle("(question)", "conv-acceptance")


def _ids(render: Dict[str, Any]) -> set:
    return {row[0] for row in render["rows"]}


# --- Demand-details questions (§7.4) ---------------------------------------

def test_status_of_idea(adapter):
    res = _run(adapter, [_tool("get_idea", idea_id="IDEA-1001"), _FINAL])
    assert res["tools_used"] == ["get_idea"]
    assert res["render"]["type"] == "table"
    assert res["render"]["rows"][0][0] == "IDEA-1001"
    assert res["render"]["rows"][0][2] == "Approved"  # Status column


def test_over_budget_ideas(adapter):
    res = _run(adapter, [_tool("list_ideas", over_budget=True), _FINAL])
    assert res["tools_used"] == ["list_ideas"]
    assert res["render"]["type"] == "table"
    assert _ids(res["render"]) == {"IDEA-1001", "IDEA-1004"}


def test_red_health_ideas(adapter):
    res = _run(adapter, [_tool("list_ideas", health="Red"), _FINAL])
    assert _ids(res["render"]) == {"IDEA-1001", "IDEA-1004"}


def test_approved_finance_ideas(adapter):
    res = _run(
        adapter,
        [_tool("list_ideas", status="Approved", business_unit="Finance"), _FINAL],
    )
    assert _ids(res["render"]) == {"IDEA-1003"}


def test_total_approved_budget_active(adapter):
    res = _run(adapter, [_tool("summarize_ideas", group_by="status"), _FINAL])
    assert res["tools_used"] == ["summarize_ideas"]
    assert res["render"]["type"] == "bar_chart"
    assert "Approved" in res["render"]["labels"]


def test_q3_estimates_for_approved(adapter):
    res = _run(adapter, [_tool("list_ideas", status="Approved"), _FINAL])
    assert _ids(res["render"]) == {"IDEA-1001", "IDEA-1002", "IDEA-1003", "IDEA-1004"}


def test_ideas_with_open_risks(adapter):
    # No server-side risk filter; the model lists ideas and reasons over them.
    res = _run(adapter, [_tool("list_ideas"), _FINAL])
    assert res["tools_used"] == ["list_ideas"]
    assert len(res["render"]["rows"]) == 8


def test_budget_of_named_idea(adapter):
    # "Customer Self-Service Portal" -> IDEA-1001 (name resolved via roster).
    res = _run(adapter, [_tool("get_idea", idea_id="IDEA-1001"), _FINAL])
    assert res["render"]["rows"][0][4] == 1200000  # Approved Budget column


# --- Audit-history questions (§7.4) ----------------------------------------

def test_budget_over_time(adapter):
    res = _run(
        adapter,
        [_tool("get_audit_history", idea_id="IDEA-1001", field="annual_approved_budget"), _FINAL],
    )
    assert res["tools_used"] == ["get_audit_history"]
    assert res["render"]["type"] == "line_chart"
    assert res["render"]["series"][0]["values"] == [900000, 1000000, 1200000]


def test_who_changed_health(adapter):
    res = _run(
        adapter,
        [_tool("get_audit_history", idea_id="IDEA-1001", field="health"), _FINAL],
    )
    render = res["render"]
    assert render["type"] == "table"
    assert all(row[1] == "health" for row in render["rows"])  # Field column
    assert render["rows"][0][4] == "Priya Nair"  # Changed By column


def test_all_changes_to_idea(adapter):
    res = _run(adapter, [_tool("get_audit_history", idea_id="IDEA-1001"), _FINAL])
    assert res["render"]["type"] == "table"
    assert len(res["render"]["rows"]) == 5


def test_when_approved(adapter):
    res = _run(
        adapter,
        [_tool("get_audit_history", idea_id="IDEA-1001", field="status"), _FINAL],
    )
    rows = res["render"]["rows"]
    assert len(rows) == 1
    assert rows[0][2] == "Submitted" and rows[0][3] == "Approved"  # Old/New


def test_changes_in_last_quarter(adapter):
    res = _run(
        adapter,
        [_tool("get_audit_history", idea_id="IDEA-1001", **{"from": "2026-04-01"}), _FINAL],
    )
    rows = res["render"]["rows"]
    assert len(rows) == 3  # entries on/after 2026-04-01
    assert all(row[0] >= "2026-04-01" for row in rows)  # Date column


# --- Cross-cutting behaviour -----------------------------------------------

def test_roster_injected_into_system_prompt(adapter):
    llm = ScriptedLLM([_FINAL])
    Orchestrator(llm, adapter).handle("hello", "conv-x")
    assert "IDEA-1001 — Customer Self-Service Portal" in (llm.seen_system or "")


def test_unmatched_question_returns_no_render(adapter):
    # Model produces a plain fallback answer with no tool calls.
    res = _run(adapter, [LLMTurn(text="I can answer questions about demand ideas...")])
    assert res["tools_used"] == []
    assert res["render"]["type"] == "none"


# --- Live-LLM acceptance smoke test (skipped without a key) ----------------

_HAS_KEY = bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY"))


@pytest.mark.skipif(not _HAS_KEY, reason="No LLM API key configured")
def test_live_llm_selects_over_budget_tool(adapter):
    from orchestrator.llm.factory import build_llm_client

    orch = Orchestrator(build_llm_client(), adapter)
    res = orch.handle("Which ideas are over budget?", "conv-live")
    assert "list_ideas" in res["tools_used"]
    assert res["render"]["type"] == "table"
    assert _ids(res["render"]) == {"IDEA-1001", "IDEA-1004"}
