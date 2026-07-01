"""Tests for the runtime adapter-switch endpoints backing the UI dropdown."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from orchestrator import main
from orchestrator.llm.base import LLMClient, LLMTurn


class _FakeLLM(LLMClient):
    @property
    def model(self) -> str:
        return "fake"

    def run(self, system, messages, tools) -> LLMTurn:
        return LLMTurn(text="ok")


@pytest.fixture(autouse=True)
def _reset_state(monkeypatch):
    # Isolate each test from the module-level orchestrator/adapter cache and
    # avoid needing a real LLM provider key configured.
    monkeypatch.setattr(main, "_orchestrator", None)
    monkeypatch.setattr(main, "_adapters", {})
    monkeypatch.setattr(main, "_active_adapter_name", "mock")
    monkeypatch.setattr(main, "build_llm_client", lambda: _FakeLLM())
    yield


@pytest.fixture
def client() -> TestClient:
    return TestClient(main.app)


def test_list_adapters_reports_mock_active(client):
    r = client.get("/api/adapters")
    assert r.status_code == 200
    assert r.json() == {"active": "mock", "available": ["mock", "planview"]}


def test_switch_to_unknown_adapter_rejected(client):
    r = client.post("/api/adapters", json={"name": "clarity"})
    assert r.status_code == 400


def test_switch_to_planview_without_config_rejected(client, monkeypatch):
    monkeypatch.setattr(main.settings, "planview_odata_base", None)
    r = client.post("/api/adapters", json={"name": "planview"})
    assert r.status_code == 400
    assert "PLANVIEW_ODATA_BASE" in r.json()["detail"]


def test_switch_to_planview_with_config_succeeds(client, monkeypatch):
    monkeypatch.setattr(
        main.settings, "planview_odata_base", "https://example.pvcloud.com/odataservice/odataservice.svc"
    )
    monkeypatch.setattr(main.settings, "planview_username", "server\\user")
    monkeypatch.setattr(main.settings, "planview_password", "pw")
    r = client.post("/api/adapters", json={"name": "planview"})
    assert r.status_code == 200
    assert r.json() == {"active": "planview"}
    assert client.get("/api/adapters").json()["active"] == "planview"
