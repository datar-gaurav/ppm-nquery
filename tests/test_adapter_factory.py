"""Tests for the PPMAdapter factory: name selection and config validation."""
from __future__ import annotations

import pytest

from orchestrator.adapters.factory import build_adapter
from orchestrator.adapters.mock import MockAdapter
from orchestrator.adapters.planview import PlanviewAdapter


def test_build_mock_adapter():
    adapter = build_adapter("mock")
    assert isinstance(adapter, MockAdapter)


def test_build_planview_adapter_requires_config(monkeypatch):
    monkeypatch.setattr("orchestrator.adapters.factory.settings.planview_odata_base", None)
    with pytest.raises(ValueError, match="PLANVIEW_ODATA_BASE"):
        build_adapter("planview")


def test_build_planview_adapter_with_config(monkeypatch):
    monkeypatch.setattr(
        "orchestrator.adapters.factory.settings.planview_odata_base",
        "https://example.pvcloud.com/odataservice/odataservice.svc",
    )
    monkeypatch.setattr("orchestrator.adapters.factory.settings.planview_username", "server\\user")
    monkeypatch.setattr("orchestrator.adapters.factory.settings.planview_password", "pw")
    adapter = build_adapter("planview")
    assert isinstance(adapter, PlanviewAdapter)


def test_build_unknown_adapter_raises():
    with pytest.raises(ValueError, match="Unknown adapter"):
        build_adapter("clarity")
